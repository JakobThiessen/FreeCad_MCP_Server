"""Cooperative cancellation of the running GUI call.

A FreeCAD kernel call (boolean, recompute, mesh, export) cannot be stopped from outside. Long operations of the bridge that loop
over several such calls ask ``checkpoint()`` between them, and only those can be cancelled while they run. No FreeCAD import.
"""

import threading

from freecad_ai_bridge.contracts import BridgeError

# functions with checkpoints, by name as dispatched by the GUI executor
CANCELLABLE = frozenset({
    ("freecad_ai_bridge.operations", "execute_batch"),                 # between steps
    ("freecad_ai_bridge.assembly_ops", "check_collisions"),            # between motion steps and component pairs
    ("freecad_ai_bridge.document_ops", "run_parameter_study"),         # between runs
    ("freecad_ai_bridge.parameter_ops", "export_configurations"),      # between configurations
    ("freecad_ai_bridge.parameter_ops", "check_parameter_ranges"),     # between range ends
})

_running = None  # future of the task the GUI thread is executing; written by the GUI thread only


def prepare(future, module, function):
    """Attach the cancel flag to the future of a queued task."""
    future.operation = (module, function)
    future.cancel_event = threading.Event()


def begin(future):
    global _running
    _running = future


def end():
    global _running
    _running = None


def running():
    return _running


def request(future) -> str:
    """Ask a running task to stop at its next checkpoint."""
    if getattr(future, "operation", None) not in CANCELLABLE:
        return "cancel_not_supported"
    future.cancel_event.set()
    return "cancel_requested"


def checkpoint(done=None):
    """Called on the GUI thread between the steps of a long loop; ``done`` says what is already finished."""
    event = getattr(_running, "cancel_event", None)
    if event is not None and event.is_set():
        raise BridgeError("cancelled", "Cancelled by cancel_job before the next step",
                          diagnostics=None if done is None else {"completed": done})
