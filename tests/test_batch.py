import importlib
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "freecad_addon"))


def step(identifier="box", operation="part_box", document="First", **arguments):
    return {"id": identifier, "operation": operation, "doc_name": document,
            "arguments": arguments or {"length": 10, "width": 10, "height": 10}}


def make_box(length: float, width: float, height: float, name: str = "Box", doc_name: str = None):
    return {"name": name}


def move_object(obj_name: str, dx: float = 0, doc_name: str = None):
    return {"name": obj_name}


class BatchTests(unittest.TestCase):
    def test_scrub_edges_validates_before_creating_result(self):
        document = Mock(Name="Doc")
        source = Mock(Name="Box")
        edge = Mock()
        techdraw = types.SimpleNamespace(scrubEdges=Mock(return_value=[edge]))
        modules = {"FreeCAD": Mock(), "FreeCADGui": Mock(), "Part": Mock(),
                   "TechDraw": techdraw}
        with patch.dict(sys.modules, modules):
            part = importlib.import_module("freecad_ai_bridge.part_ops")
            geometry = importlib.import_module("freecad_ai_bridge.geometry_ops")
            with patch.object(part, "_get_doc", return_value=document), \
                    patch.object(geometry, "_resolve", return_value=(document, source, edge, "edge")), \
                    patch.object(part, "_feature_from_shape") as create, \
                    patch.object(part, "_shape_result", return_value={"name": "Cleaned"}):
                selection = {"document": "Doc", "object": "Box", "revision": "session:1", "subelement": "Edge1"}
                result = part.scrub_edges("Doc", [selection, selection])
                self.assertEqual(result["input_edges"], 2)
                self.assertEqual(result["output_edges"], 1)
                self.assertEqual(result["source_names"], ["Box"])
                self.assertFalse(result["parametric"])
                techdraw.scrubEdges.assert_called_once_with([edge.copy.return_value, edge.copy.return_value])
                self.assertEqual(edge.copy.call_count, 2)
                create.assert_called_once()
                create.reset_mock()
                for selections in ([], [selection] * 257):
                    with self.assertRaises(ValueError):
                        part.scrub_edges("Doc", selections)
                with patch.object(geometry, "_resolve", return_value=(document, source, edge, "face")):
                    with self.assertRaises(ValueError) as caught:
                        part.scrub_edges("Doc", [selection])
                    self.assertEqual(caught.exception.code, "invalid_reference")
                with patch.dict(sys.modules, {"TechDraw": types.SimpleNamespace()}):
                    with self.assertRaises(ValueError) as caught:
                        part.scrub_edges("Doc", [selection])
                    self.assertEqual(caught.exception.code, "unsupported_feature")
                with patch.object(techdraw, "scrubEdges", return_value=[]):
                    with self.assertRaises(ValueError) as caught:
                        part.scrub_edges("Doc", [selection])
                    self.assertEqual(caught.exception.code, "operation_failed")
                create.assert_not_called()

    def test_empty_or_invalid_part_features_are_not_successful(self):
        modules = {"FreeCAD": Mock(), "FreeCADGui": Mock(), "Part": Mock()}
        with patch.dict(sys.modules, modules):
            sys.modules.pop("freecad_ai_bridge.part_ops", None)
            part = importlib.import_module("freecad_ai_bridge.part_ops")
            for empty, valid in [(True, False), (False, False)]:
                obj = Mock(Name="BadFillet")
                obj.Shape.isNull.return_value = empty
                obj.Shape.isValid.return_value = valid
                with self.subTest(empty=empty, valid=valid), self.assertRaisesRegex(RuntimeError, "empty or invalid"):
                    part._shape_result(obj)

    def setUp(self):
        self.documents = {name: Mock(Name=name, HasPendingTransaction=False, Objects=[])
                          for name in ["First", "Second"]}
        modules = {"FreeCAD": types.SimpleNamespace(listDocuments=lambda: self.documents,
                               getActiveTransaction=lambda: None)}
        self.modules = patch.dict(sys.modules, modules)
        self.modules.start()
        sys.modules.pop("freecad_ai_bridge.batch", None)
        self.batch = importlib.import_module("freecad_ai_bridge.batch")
        self.resolve = patch.object(self.batch, "resolve_function", side_effect=lambda module, function:
                                    move_object if function == "move_object" else make_box)
        self.resolve.start()

    def tearDown(self):
        self.resolve.stop()
        self.modules.stop()

    def test_preview_validates_backward_refs_without_mutations(self):
        result = self.batch.run_batch([step(), step("move", "move_object", obj_name={"$ref": "box"}, dx=2)], preview=True)
        self.assertEqual(result["status"], "preview")
        self.assertEqual([entry["status"] for entry in result["steps"]], ["planned", "planned"])
        for doc in self.documents.values():
            doc.openTransaction.assert_not_called()
            doc.recompute.assert_not_called()

    def test_exact_limit_and_payload_limit(self):
        result = self.batch.run_batch([step(f"box{index}") for index in range(100)], preview=True)
        self.assertEqual(len(result["steps"]), 100)
        with self.assertRaises(ValueError):
            self.batch.run_batch([step(name="large" * 15000, length=1, width=1, height=1)], preview=True)
        for options in [{"atomic": "false"}, {"preview": "true"}]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.batch.run_batch([step()], **options)

    def test_success_resolves_names_and_commits_once(self):
        executor = Mock()
        executor._execute_function.side_effect = [{"name": "Box001"}, {"name": "Box001", "position": {"x": 2}}]
        module = types.SimpleNamespace(GuiExecutor=lambda: executor)
        with patch.dict(sys.modules, {"freecad_ai_bridge.gui_executor": module}):
            result = self.batch.run_batch([step(), step("move", "move_object", obj_name={"$ref": "box"}, dx=2)])
        self.assertEqual(result["status"], "succeeded")
        self.assertIn('"obj_name": "Box001"', executor._execute_function.call_args.args[2])
        self.documents["First"].commitTransaction.assert_called_once()
        self.documents["First"].openTransaction.assert_called_once()
        self.assertEqual(result["steps"][1]["references"], [{"document": "First", "object": "Box001"}])
        self.assertIsNone(executor._transaction_owner)

    def test_invalid_batches_fail_before_any_mutation(self):
        cases = [[], [step()] * 101, [step(), step()], [step(operation="execute_python")],
                 [step(operation="export_step")], [step(length=-1, width=1, height=1)],
                 [step(length=True, width=1, height=1)], [step(length="1", width=1, height=1)],
                 [step(length=1, width=1, height=1, unknown=2)],
                 [step("move", "move_object", obj_name={"$ref": "later"}), step("later")],
                 [step(), step("move", "move_object", "Second", obj_name={"$ref": "box"})],
                 [step(), step("other", document="Second")]]
        for steps in cases:
            with self.subTest(steps=steps), self.assertRaises(ValueError):
                self.batch.run_batch(steps)
        for doc in self.documents.values():
            doc.openTransaction.assert_not_called()

    def test_sketch_profile_step_is_validated_before_any_mutation(self):
        circle = {"kind": "circle", "diameter": 5}

        def add_profile(sketch_name: str, name: str, profile: dict, construction: bool = False, doc_name: str = None):
            return {"name": sketch_name}

        def profile(**changes):
            return step("hole", "sketch_add_profile", **{"sketch_name": "Sketch", "name": "Hole", "profile": circle, **changes})

        sys.modules["FreeCAD"].Vector = Mock()
        sys.modules.pop("freecad_ai_bridge.sketch_profiles", None)
        self.addCleanup(sys.modules.pop, "freecad_ai_bridge.sketch_profiles", None)
        with patch.dict(sys.modules, {"Part": Mock(), "Sketcher": Mock()}), \
                patch.object(self.batch, "resolve_function", return_value=add_profile):
            result = self.batch.run_batch([profile(), profile(construction=True) | {"id": "guide"}], preview=True)
            self.assertEqual([entry["effect"] for entry in result["steps"]], ["add constrained profile to an existing sketch"] * 2)
            self.assertEqual(result["steps"][0]["references"], [{"document": "First", "object": "Sketch"}])
            for changes in ({"profile": {"$ref": "box"}}, {"profile": "circle"}, {"profile": {"kind": "circle"}}, {"name": "1a"},
                            {"profile": dict(circle, diameter=-1)}, {"construction": 1}, {"sketch_name": {"$ref": "box"}},
                            {"profile": {"kind": "hole_grid", "count_x": 50, "count_y": 3, "pitch_x": 9, "pitch_y": 9, "hole_diameter": 3}}):
                with self.subTest(changes=changes), self.assertRaises(ValueError) as caught:
                    self.batch.run_batch([step() | {"operation": "sketch_add_profile", "id": "ok", "arguments": profile()["arguments"]},
                                          profile(**changes)])
                self.assertEqual(caught.exception.code, "invalid_batch")
        self.documents["First"].openTransaction.assert_not_called()

    def test_partdesign_steps_check_reference_kinds_before_any_mutation(self):
        def create_body(name: str = "Body", doc_name: str = None):
            return {"name": name}

        def create_sketch(name: str = "Sketch", plane: str = "XY", offset: float = 0.0, body_name: str = None, doc_name: str = None):
            return {"name": name}

        def pad(sketch_name: str, length: float, name: str = "Pad", symmetric: bool = False, second_length: float = None,
                target_selection: dict = None, doc_name: str = None):
            return {"name": name}

        functions = {"create_body": create_body, "create_sketch": create_sketch, "pad": pad, "make_box": make_box}
        body = step("body", "partdesign_body", name="Body")
        sketch = step("sketch", "create_sketch", body_name={"$ref": "body"})
        solid = step("pad", "partdesign_pad", sketch_name={"$ref": "sketch"}, length=5)
        with patch.object(self.batch, "resolve_function", side_effect=lambda module, function: functions[function]):
            result = self.batch.run_batch([body, sketch, solid], preview=True)
            self.assertEqual([entry["effect"] for entry in result["steps"]],
                             ["create PartDesign Body", "create sketch", "create feature; source objects may be hidden"])
            selection = {"document": "First", "object": "Pad", "revision": "a:1", "subelement": "Face1"}
            for steps, message in (
                    ([body, sketch, step("pad", "partdesign_pad", sketch_name={"$ref": "body"}, length=5)], "cannot refer to a partdesign_body"),
                    ([step(), step("sketch", "create_sketch", body_name={"$ref": "box"})], "cannot refer to a part_box"),
                    ([body, solid, sketch], "earlier same-document step"),
                    ([body, sketch, step("pad", "partdesign_pad", sketch_name={"$ref": "sketch"}, length=5, target_selection=selection)], "stale"),
                    ([body, sketch, step("pad", "partdesign_pad", sketch_name={"$ref": "sketch"}, length=0)], "positive"),
                    ([body, sketch, step("pad", "partdesign_pad", sketch_name={"$ref": "sketch"}, length=5, second_length=-1)], "positive"),
                    ([body, sketch, step("pad", "partdesign_pad", sketch_name={"$ref": "sketch"}, length=5, symmetric=1)], "Invalid type"),
                    ([body, sketch, step("pad", "partdesign_pad", sketch_name={"$ref": "sketch"}, length={"$ref": "body"})], "object-name")):
                with self.subTest(message=message), self.assertRaisesRegex(ValueError, message) as caught:
                    self.batch.run_batch(steps)
                self.assertEqual(caught.exception.code, "invalid_batch")
        self.documents["First"].openTransaction.assert_not_called()

    def test_dressup_steps_take_an_edge_filter(self):
        def fillet(base_name: str, edges: list = None, radius: float = None, name: str = "Fillet", doc_name: str = None,
                   edge_filter: dict = None):
            return {"name": name}

        def chamfer(base_name: str, edges: list = None, size: float = None, second_size: float = None, doc_name: str = None,
                    edge_filter: dict = None):
            return {"name": "Chamfer"}

        def part_fillet(obj_name: str, edges: list = None, radius: float = None, doc_name: str = None, edge_filter: dict = None):
            return {"name": "Fillet"}

        def pad(sketch_name: str, length: float, doc_name: str = None):
            return {"name": "Pad"}

        def ref(identifier):
            return {"$ref": identifier}

        functions = {function.__name__: function for function in (fillet, chamfer, part_fillet, pad, make_box)}
        good = {"filters": {"convexity": "convex", "on_face": {"geometry_type": "plane", "normal": [0, 0, 1]}}, "expected_count": 4}
        base = [step("box"), step("pad", "partdesign_pad", sketch_name="Sketch", length=5)]
        with patch.dict(sys.modules, {"FreeCADGui": types.SimpleNamespace()}), patch.object(
                self.batch.FreeCAD, "addDocumentObserver", create=True), patch.object(self.batch, "resolve_function",
                side_effect=lambda module, function: functions[function]):
            self.batch.run_batch(base + [step("round", "partdesign_fillet", base_name=ref("pad"), radius=1, edge_filter=good),
                                         step("bevel", "partdesign_chamfer", base_name=ref("round"), size=1, edge_filter=good),
                                         step("part", "part_fillet", obj_name=ref("box"), radius=1, edge_filter=good),
                                         step("legacy", "part_fillet", obj_name=ref("box"), radius=1, edges=["Edge1"])], preview=True)
            for operation, arguments, message in (
                    ("partdesign_fillet", dict(base_name=ref("box"), radius=1, edge_filter=good), "cannot refer to a part_box"),
                    ("partdesign_fillet", dict(base_name=ref("pad"), edge_filter=good), "requires radius"),
                    ("partdesign_fillet", dict(base_name=ref("pad"), radius=0, edge_filter=good), "positive"),
                    ("partdesign_fillet", dict(base_name=ref("pad"), radius=1), "either edges or edge_filter"),
                    ("partdesign_fillet", dict(base_name=ref("pad"), radius=1, edges=["Edge1"]), "use edge_filter"),
                    ("partdesign_chamfer", dict(base_name=ref("pad"), size=1, second_size=-1, edge_filter=good), "positive"),
                    ("part_fillet", dict(obj_name=ref("box"), radius=1, edges=["Edge1"], edge_filter=good), "either edges or edge_filter"),
                    ("part_fillet", dict(obj_name=ref("box"), radius=1, edge_filter=ref("pad")), "requires filters"),
                    ("part_fillet", dict(obj_name=ref("box"), radius=1, edge_filter=dict(good, expected_count=0)), "expected_count"),
                    ("part_fillet", dict(obj_name=ref("box"), radius=1, edge_filter=dict(good, filters={"convexity": "outer"})), "convexity")):
                with self.subTest(message=message), self.assertRaisesRegex(ValueError, message) as caught:
                    self.batch.run_batch(base + [step("bad", operation, **arguments)])
                self.assertEqual(caught.exception.code, "invalid_batch")
        self.documents["First"].openTransaction.assert_not_called()

    def test_pattern_and_loft_references_are_checked_and_resolved(self):
        received = {}

        def create_body(name: str = "Body", doc_name: str = None):
            return {"name": name}

        def create_sketch(name: str = "Sketch", body_name: str = None, doc_name: str = None):
            return {"name": name}

        def pad(sketch_name: str, length: float, name: str = "Pad", doc_name: str = None):
            return {"name": name}

        def create_datum(body_name: str, kind: str, name: str = None, support_selection: dict = None, doc_name: str = None):
            return {"name": name}

        def linear_pattern(feature_name: str, length: float = 100.0, occurrences: int = 3, feature_names: list = None,
                           direction_name: str = None, doc_name: str = None):
            return {"name": "LinearPattern"}

        def multi_transform(feature_names: list, transformations: list, name: str = "Multi", doc_name: str = None):
            return {"name": name}

        def loft(sketch_names: list, name: str = "Loft", doc_name: str = None):
            return {"name": name}

        functions = {function.__name__: function for function in
                     (create_body, create_sketch, pad, create_datum, linear_pattern, multi_transform, loft)}

        def ref(identifier):
            return {"$ref": identifier}

        base = [step("body", "partdesign_body", name="Body"), step("s1", "create_sketch", name="S1", body_name=ref("body")),
                step("s2", "create_sketch", name="S2", body_name=ref("body")),
                step("pad", "partdesign_pad", sketch_name=ref("s1"), length=5, name="PadA"),
                step("axis", "partdesign_datum", body_name=ref("body"), kind="Axis", name="AxisA"),
                step("plane", "partdesign_datum", body_name=ref("body"), kind="plane", name="PlaneA")]
        chain = [{"type": "linear", "direction_name": ref("axis"), "length": 5, "occurrences": 2},
                 {"type": "mirrored", "plane_name": ref("plane")}]
        good = [step("linear", "partdesign_linear_pattern", feature_name=ref("pad"), feature_names=[ref("pad"), "Other"], direction_name=ref("axis")),
                step("multi", "partdesign_multi_transform", feature_names=[ref("pad")], transformations=chain),
                step("loft", "partdesign_loft", sketch_names=[ref("s1"), ref("s2")])]

        class Executor:
            def _execute_function(self, module, function, args_json):
                received[function] = json.loads(args_json)
                return functions[function](**received[function])

        with patch.object(self.batch, "resolve_function", side_effect=lambda module, function: functions[function]):
            preview = self.batch.run_batch(base + good, preview=True)
            self.assertEqual(preview["steps"][6]["references"], [{"document": "First", "object": "Other"}])
            for bad, message in (
                    (step("bad", "partdesign_linear_pattern", feature_name=ref("s1")), "cannot refer to a create_sketch"),
                    (step("bad", "partdesign_linear_pattern", feature_name=ref("pad"), direction_name=ref("plane")), "kind 'axis'"),
                    (step("bad", "partdesign_linear_pattern", feature_name=ref("pad"), feature_names=[ref("s1")]), "cannot refer"),
                    (step("bad", "partdesign_linear_pattern", feature_name=ref("pad"), feature_names=[1]), "takes object names"),
                    (step("bad", "partdesign_linear_pattern", feature_name=ref("pad"), feature_names=[ref("later")]), "earlier"),
                    (step("bad", "partdesign_loft", sketch_names=[ref("s1"), ref("pad")]), "cannot refer to a partdesign_pad"),
                    (step("bad", "partdesign_multi_transform", feature_names=[ref("pad")],
                          transformations=[{"type": "mirrored", "plane_name": ref("axis")}]), "kind 'plane'"),
                    (step("bad", "partdesign_multi_transform", feature_names=[ref("pad")],
                          transformations=[{"type": "linear", "length": ref("pad"), "occurrences": 2}]), "object-name"),
                    (step("bad", "partdesign_datum", body_name=ref("body"), kind="plane", support_selection={"object": "Pad"}), "stale")):
                with self.subTest(message=message), self.assertRaisesRegex(ValueError, message) as caught:
                    self.batch.run_batch(base + [bad])
                self.assertEqual(caught.exception.code, "invalid_batch")
            with patch.dict(sys.modules, {"freecad_ai_bridge.gui_executor": types.SimpleNamespace(GuiExecutor=Executor)}):
                result = self.batch.run_batch(base + good, atomic=False)
        self.assertEqual(result["status"], "succeeded", result)
        self.assertEqual((received["linear_pattern"]["feature_names"], received["linear_pattern"]["direction_name"]), (["PadA", "Other"], "AxisA"))
        self.assertEqual([entry.get("direction_name") or entry["plane_name"] for entry in received["multi_transform"]["transformations"]],
                         ["AxisA", "PlaneA"])
        self.assertEqual(received["loft"]["sketch_names"], ["S1", "S2"])
        self.assertEqual(chain[0]["direction_name"], ref("axis"))  # the caller's steps stay untouched

    def test_foreign_transaction_and_missing_document_rejected(self):
        self.documents["Second"].HasPendingTransaction = True
        with self.assertRaises(ValueError) as caught:
            self.batch.run_batch([step(), step("other", document="Second")], atomic=False)
        self.assertEqual(caught.exception.code, "transaction_conflict")
        with self.assertRaises(ValueError) as caught:
            self.batch.run_batch([step(document="Missing")])
        self.assertEqual(caught.exception.code, "document_not_found")
        self.documents["First"].openTransaction.assert_not_called()

    def test_atomic_rollback_and_nonatomic_partial_status(self):
        executor = Mock()
        executor._execute_function.side_effect = [{"name": "Box"}, ValueError("bad edge")]
        module = types.SimpleNamespace(GuiExecutor=lambda: executor)
        steps = [step(), step("other"), step("last")]
        with patch.dict(sys.modules, {"freecad_ai_bridge.gui_executor": module}):
            result = self.batch.run_batch(steps)
        self.assertEqual(result["status"], "rolled_back")
        self.assertEqual([entry["status"] for entry in result["steps"]], ["rolled_back", "failed", "not_executed"])
        self.assertIsNone(result["steps"][0]["data"])
        self.documents["First"].abortTransaction.assert_called_once()
        self.documents["First"].commitTransaction.assert_not_called()
        executor._execute_function.side_effect = [{"name": "Box"}, ValueError("bad edge")]
        with patch.dict(sys.modules, {"freecad_ai_bridge.gui_executor": module}):
            result = self.batch.run_batch([step(), step("other", document="Second"), step("last")], atomic=False)
        self.assertEqual(result["status"], "partial")
        self.assertEqual([entry["status"] for entry in result["steps"]], ["succeeded", "failed", "not_executed"])


if __name__ == "__main__":
    unittest.main()
