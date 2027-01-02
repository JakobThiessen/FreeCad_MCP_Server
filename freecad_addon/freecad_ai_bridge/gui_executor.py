"""GUI Thread Executor - dispatches operations to FreeCAD's main thread.

FreeCAD's GUI is Qt-based and single-threaded. All document/GUI operations
must run on the main thread. This module uses a queue + QTimer pattern to
safely dispatch operations from the RPC thread to the GUI thread.
"""

import json
import inspect
import math
import os
import queue
from contextlib import nullcontext
from concurrent.futures import Future, TimeoutError as FutureTimeoutError
from typing import Any

try:
    from PySide6 import QtCore
except ImportError:
    from PySide2 import QtCore

import FreeCAD
import FreeCADGui

from freecad_ai_bridge import cancel

GUI_TIMEOUT_ENVIRONMENT = "FREECAD_MCP_GUI_TIMEOUT_SECONDS"


def default_gui_timeout() -> float:
    """GUI-thread wait limit: 30 s, or FREECAD_MCP_GUI_TIMEOUT_SECONDS (finite, 1..3600); invalid values fall back to 30."""
    raw = os.environ.get(GUI_TIMEOUT_ENVIRONMENT, "").strip()
    try:
        value = float(raw) if raw else 30.0
    except ValueError:
        return 30.0
    return value if math.isfinite(value) and 1 <= value <= 3600 else 30.0


def _make_waker(executor):
    """Create the GUI-thread waker (called from start(), which runs on the GUI thread, so the object belongs to it).

    A signal emitted from any thread runs the executor on the GUI thread at once (queued connection). Without it a call waited for the
    next 50 ms polling tick: with 10-20 thousand calls in a total run that is minutes of idle time. The polling timer stays as the
    safety net (a missed wake-up is picked up within 50 ms). The class is built here so that importing this module needs no real Qt."""

    class _Waker(QtCore.QObject):
        wake = QtCore.Signal()

        def __init__(self):
            super().__init__()
            self.wake.connect(self._run, QtCore.Qt.QueuedConnection)

        @QtCore.Slot()
        def _run(self):
            executor._drain()

    return _Waker()


class _Task:
    """A single operation to execute on the GUI thread."""

    def __init__(self, code: str = None, module: str = None, function: str = None, args_json: str = None):
        self.code = code
        self.module = module
        self.function = function
        self.args_json = args_json
        self.future = Future()
        cancel.prepare(self.future, module, function)


class GuiExecutor:
    """Executes operations on the FreeCAD GUI thread via QTimer dispatch."""

    def __init__(self):
        self._task_queue: queue.Queue[_Task] = queue.Queue()
        self._timer = None
        self._running = False
        self._transaction_owner = None
        self._draining = False

    def start(self):
        """Start the QTimer-based processing loop."""
        self._running = True
        try:
            self._waker = _make_waker(self)
        except Exception:  # no usable Qt signal support: the polling timer alone still serves the queue
            self._waker = None
        self._schedule_next()

    def _notify(self):
        """Wake the GUI thread for a freshly queued task (any thread)."""
        waker = getattr(self, "_waker", None)
        if waker is not None:
            try:
                waker.wake.emit()
            except RuntimeError:
                pass  # the waker is gone (shutdown); the polling timer still serves the queue

    def stop(self):
        """Stop processing."""
        self._running = False
        while True:
            try:
                task = self._task_queue.get_nowait()
            except queue.Empty:
                break
            if not task.future.done():
                task.future.set_exception(RuntimeError("GUI executor stopped"))

    def _schedule_next(self):
        """Schedule the next queue check on the GUI thread."""
        if self._running:
            QtCore.QTimer.singleShot(50, self._process_queue)

    def _process_queue(self):
        """Polling tick (runs on GUI thread): drain the queue and schedule the next tick."""
        if not self._running:
            return
        self._drain()
        self._schedule_next()

    def _drain(self):
        """Process pending tasks, at most 10 per call (runs on GUI thread)."""
        if not self._running or self._draining:
            return  # never nest: a wake-up that arrives while a task pumps the Qt event loop (updateGui) waits for the outer loop
        self._draining = True
        try:
            self._drain_locked()
        finally:
            self._draining = False
        if not self._task_queue.empty():
            self._notify()  # more than 10 queued, or arrived while draining: continue right away

    def _drain_locked(self):
        processed = 0
        while not self._task_queue.empty() and processed < 10:
            try:
                task = self._task_queue.get_nowait()
            except queue.Empty:
                break

            processed += 1
            if not task.future.set_running_or_notify_cancel():
                continue
            cancel.begin(task.future)
            try:
                if task.code is not None:
                    result = self._execute_code(task.code)
                elif task.module is not None:
                    result = self._execute_function(task.module, task.function, task.args_json)
                else:
                    raise ValueError("Task has no code or function")
                task.future.set_result(result)
            except Exception as e:
                task.future.set_exception(e)
            finally:
                cancel.end()

    def _execute_code(self, code: str) -> Any:
        """Execute arbitrary Python code and return result."""
        from freecad_ai_bridge import approval

        if approval.mode() != "off":
            approval.require("Run Python code (developer mode)")
        import FreeCAD
        import FreeCADGui
        global_ns = {"__builtins__": __builtins__, "FreeCAD": FreeCAD, "FreeCADGui": FreeCADGui}
        exec(code, global_ns, global_ns)

        # Recompute and update GUI
        if FreeCAD.ActiveDocument:
            FreeCAD.ActiveDocument.recompute()
        if FreeCAD.GuiUp:
            FreeCADGui.updateGui()

        return global_ns.get("result", global_ns.get("__result__", None))

    def _execute_function(self, module: str, function: str, args_json: str) -> Any:
        """Execute a specific function from a module."""
        from freecad_ai_bridge.security import resolve_function
        from freecad_ai_bridge.contracts import BridgeError
        from freecad_ai_bridge.transactions import document_transaction

        func = resolve_function(module, function)
        args = json.loads(args_json) if args_json else []

        if module == "freecad_ai_bridge.operations" and function in {"get_capabilities", "resolve_reference", "execute_batch"}:
            if not isinstance(args, dict):
                raise ValueError("Contract operation arguments must be an object")
            return func(**args)

        signature = inspect.signature(func)
        if isinstance(args, dict):
            partial = signature.bind_partial(**args)
        elif isinstance(args, list):
            partial = signature.bind_partial(*args)
        else:
            raise BridgeError("invalid_arguments", "Function arguments must be an object or array")
        # Bridge API 1.0.0: an operation on a document must name it; nothing falls back to the active document.
        document_parameter = "name" if function in {"save_document", "close_document"} else "doc_name"
        doc_name = partial.arguments.get(document_parameter)
        # inspect_ifc and analyze_gcode read a file and ignore a document.
        if document_parameter in signature.parameters and function not in {"inspect_ifc", "analyze_gcode"} and (
                doc_name is None or doc_name == ""):
            raise BridgeError("document_required", f"An explicit document Name is required ({document_parameter}); "
                              "the active document is never used instead")
        bound = signature.bind(*partial.args, **partial.kwargs)
        doc = FreeCAD.listDocuments().get(doc_name) if doc_name is not None else None
        if doc_name is not None and doc is None:
            raise BridgeError("document_not_found", f"Document '{doc_name}' is not open", [{"document": doc_name}])
        from freecad_ai_bridge import headless

        if headless.needs_gui(module, function):
            raise BridgeError("gui_required", f"'{function}' needs the FreeCAD GUI; the bridge is running without one")
        mutates = (
            module in {"freecad_ai_bridge.part_ops", "freecad_ai_bridge.partdesign_ops",
                       "freecad_ai_bridge.sketcher_ops", "freecad_ai_bridge.assembly_ops",
                       "freecad_ai_bridge.assist_ops", "freecad_ai_bridge.sheetmetal_ops", "freecad_ai_bridge.frame_ops",
                       "freecad_ai_bridge.recipes",
                       "freecad_ai_bridge.standard_ops", "freecad_ai_bridge.weld_ops", "freecad_ai_bridge.gear_ops",
                       "freecad_ai_bridge.drivetrain_ops", "freecad_ai_bridge.laser_ops", "freecad_ai_bridge.print_ops", "freecad_ai_bridge.steel_ops", "freecad_ai_bridge.carpentry_ops", "freecad_ai_bridge.roof_ops", "freecad_ai_bridge.wood_ops", "freecad_ai_bridge.mill_ops", "freecad_ai_bridge.engine_ops", "freecad_ai_bridge.emotor_ops", "freecad_ai_bridge.valve_ops", "freecad_ai_bridge.spring_ops"}
            and function not in {"get_sketch_info", "validate_shape", "bend_table", "design", "check_pair",
                                 "select_bearing", "check_timber", "design_stair", "nesting", "check_valves", "design_cam", "motor_data", "seal_design", "check"}
        ) or function in {"delete_object", "set_visibility", "set_color", "set_transparency", "import_step", "import_stl"}
        if module == "freecad_ai_bridge.assembly_ops":
            mutates = function not in {"inspect_assembly", "check_collisions", "get_bom", "export_bom", "check_bom", "summarize_bom",
                                      "bom_to_spreadsheet"}  # these refresh the BOM themselves; bom_to_spreadsheet opens its own transaction
        if module == "freecad_ai_bridge.draft_ops":
            mutates = function != "inspect_element"
        if module == "freecad_ai_bridge.bim_ops":
            mutates = function not in {"inspect", "quantities", "inspect_ifc", "export_ifc"}
            if doc and function == "export_ifc" and (doc.HasPendingTransaction or FreeCAD.getActiveTransaction()):
                raise BridgeError("transaction_conflict", "Cannot export during another caller's transaction", [{"document": doc.Name}])
        if module == "freecad_ai_bridge.fem_ops":
            mutates = function not in {"inspect_analysis", "check_analysis", "start_solve", "solve_status", "cancel_solve", "get_results",
                                       "show_results"}
        if module == "freecad_ai_bridge.cam_ops":
            mutates = function not in {"inspect_job", "preview_delete", "check_job", "export_gcode", "analyze_gcode"}
            if doc and function == "export_gcode" and (doc.HasPendingTransaction or FreeCAD.getActiveTransaction()):
                raise BridgeError("transaction_conflict", "Cannot export during another caller's transaction", [{"document": doc.Name}])
        if module == "freecad_ai_bridge.parameter_ops":
            # export_configurations and check_parameter_ranges manage their own aborted transactions
            mutates = function in {"manage_configurations", "manage_parameters"}
        if module == "freecad_ai_bridge.lint_ops":
            mutates = False  # read-only model lint
        if module == "freecad_ai_bridge.mesh_ops":
            mutates = function != "inspect_mesh"
        if module == "freecad_ai_bridge.exchange_ops":
            mutates = function == "import_model"
            if doc and function == "export_model" and (doc.HasPendingTransaction or FreeCAD.getActiveTransaction()):
                raise BridgeError("transaction_conflict", "Cannot export during another caller's transaction", [{"document": doc.Name}])
        if module == "freecad_ai_bridge.techdraw_ops":
            # the BOM tools refresh the BOM outside the undo history, then open their own transaction
            mutates = function not in {"list_templates", "list_geometry", "inspect_page", "export_page", "create_bom_table",
                                       "create_balloons", "update_bom_annotations"}
            if doc and function == "export_page" and (doc.HasPendingTransaction or FreeCAD.getActiveTransaction()):
                raise BridgeError("transaction_conflict", "Cannot export during another caller's transaction",
                                  [{"document": doc.Name}])
        if module == "freecad_ai_bridge.document_ops":
            mutates = function not in {"inspect_document", "activate_document", "get_properties",
                                       "save_document_safe", "close_document_safe", "get_expressions",
                                       "read_spreadsheet", "get_dependencies", "preview_delete",
                                       "run_parameter_study", "inspect_varset"}  # the study manages its own rolled-back transaction
            if doc and function in {"save_document_safe", "close_document_safe", "activate_document"} and doc.HasPendingTransaction:
                raise BridgeError("transaction_conflict", "Document has an open transaction owned by another caller",
                                  [{"document": doc.Name}])
        if doc and function in {"undo", "redo", "save_document", "close_document"} and doc.HasPendingTransaction:
            raise BridgeError("transaction_conflict", "Document has an open transaction owned by another caller",
                              [{"document": doc.Name}])
        if mutates and doc is None:
            raise BridgeError("document_not_found", "No document named")
        from freecad_ai_bridge import approval

        approval.check(module, function, dict(bound.arguments), mutates, doc)
        if doc:
            for key in ("obj_name", "base_name", "tool_name", "sketch_name", "feature_name", "spine_name", "body_name",
                        "assembly_name", "component_name", "joint_name", "analysis_name", "bom_name"):
                name = bound.arguments.get(key)
                if name is not None and doc.getObject(name) is None:
                    raise BridgeError("object_not_found", f"Object '{name}' is not in '{doc.Name}'",
                                      [{"document": doc.Name, "object": name}])
        defer_recompute = (module == "freecad_ai_bridge.assembly_ops" and
                           function == "set_component_pose" and
                           bound.arguments.get("solve", True) is False)
        context = document_transaction(doc, f"MCP: {function}", self._transaction_owner is doc,
                                       recompute=not defer_recompute) if mutates else nullcontext()
        activation = nullcontext()
        if doc is not None and module in {"freecad_ai_bridge.draft_ops", "freecad_ai_bridge.exchange_ops", "freecad_ai_bridge.bim_ops",
                                                 "freecad_ai_bridge.cam_ops", "freecad_ai_bridge.sheetmetal_ops"}:
            from freecad_ai_bridge.draft_ops import _active

            activation = _active(doc)
        face_looks = None
        if doc is not None and function in {"undo", "redo"}:  # view colours are not part of FreeCAD's undo history
            from freecad_ai_bridge import face_colors

            face_looks = face_colors.snapshot(doc)
        with activation:
            with context:
                result = func(*bound.args, **bound.kwargs)
                if face_looks is not None:
                    face_colors.restore(doc, face_looks)
                if mutates and not defer_recompute:
                    doc.recompute()
                    if module == "freecad_ai_bridge.document_ops":
                        from freecad_ai_bridge.document_ops import _validate_document

                        _validate_document(doc)
                    if isinstance(result, dict) and result.get("shape_valid") is False:
                        raise RuntimeError("Operation produced invalid geometry")
                    json.dumps(result, allow_nan=False)
                if doc and (mutates or function in {"undo", "redo"}) and any(
                        obj.isDerivedFrom("TechDraw::DrawViewPart") and "MCPSourceNames" in obj.PropertiesList
                        for obj in doc.Objects):
                    from freecad_ai_bridge.techdraw_ops import _finish_projection

                    _finish_projection()
            if mutates and FreeCAD.GuiUp:
                FreeCADGui.updateGui()
        return result

    def run(self, code: str, timeout: float = None) -> Any:
        """Submit code for execution on GUI thread and wait for result."""
        return self._submit(_Task(code=code), timeout)

    def run_function(self, module: str, function: str, args_json: str, timeout: float = None) -> Any:
        """Submit a function call for execution on GUI thread and wait for result."""
        return self._submit(_Task(module=module, function=function, args_json=args_json), timeout)

    def submit_function(self, module: str, function: str, args_json: str) -> Future:
        """Submit a function call and return its future without waiting."""
        if not self._running:
            raise RuntimeError("GUI executor is not running")
        task = _Task(module=module, function=function, args_json=args_json)
        self._task_queue.put(task)
        self._notify()
        return task.future

    def _submit(self, task, timeout):
        if not self._running:
            raise RuntimeError("GUI executor is not running")
        if timeout is None:
            timeout = default_gui_timeout()
        self._task_queue.put(task)
        self._notify()
        try:
            return task.future.result(timeout)
        except FutureTimeoutError as error:
            cancelled = task.future.cancel()
            status = "cancelled before execution" if cancelled else "already running; it may still complete"
            raise TimeoutError(f"GUI execution timed out after {timeout}s ({status})") from error
