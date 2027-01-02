import ast
import asyncio
import os
import subprocess
import importlib
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from freecad_mcp import server  # noqa: E402 - sys.path must be set before this import
from freecad_mcp import app  # noqa: E402 - sys.path must be set before this import
from freecad_mcp.connection import FreeCADRemoteError  # noqa: E402 - sys.path must be set before this import


def _host_tree():
    """One syntax tree over every host module that registers or forwards tools."""
    package = ROOT / "src/freecad_mcp"
    paths = [package / "app.py", package / "server.py", *sorted((package / "tools").glob("*.py"))]
    return ast.Module(body=[node for path in paths for node in ast.parse(path.read_text(encoding="utf-8")).body], type_ignores=[])


class ToolContractTests(unittest.TestCase):
    def test_stage11c_exchange_schemas_and_forwarding(self):
        with patch.object(app._conn, "call_function", return_value={"references": []}) as call:
            response = server.exchange_export("Doc", ["Assembly"], "C:/Temp/assembly.step",
                server.StepExchange(format="step", step_schema="AP242"))
            self.assertEqual(response.status, "success")
            call.assert_called_once_with("freecad_ai_bridge.exchange_ops", "export_model", doc_name="Doc",
                obj_names=["Assembly"], path="C:/Temp/assembly.step", options={"format": "step", "step_schema": "AP242"}, overwrite=False)
        for options in [{"format": "step"}, {"format": "step", "step_schema": "AP203"},
                        {"format": "stl", "encoding": "binary", "linear_deflection": True},
                        {"format": "obj", "angular_deflection": 4}, {"format": "svg", "code": "pass"}]:
            with self.subTest(options=options), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool("exchange_export", dict(doc_name="Doc", obj_names=["Box"], path="C:/Temp/test.step", options=options)))
                call.assert_not_called()

    def test_stage11b_mesh_schemas_and_forwarding(self):
        with patch.object(app._conn, "call_function", return_value={"reference": {"document": "Doc", "object": "Mesh"}}) as call:
            self.assertEqual(server.mesh_from_shape("Doc", "Box", 0.05, 0.2).status, "success")
            call.assert_called_once_with("freecad_ai_bridge.mesh_ops", "from_shape", doc_name="Doc", obj_name="Box",
                linear_deflection=0.05, angular_deflection=0.2, name="Mesh")
        for tool, arguments in [("mesh_create", dict(doc_name="Doc", facets=[])),
                                ("mesh_create", dict(doc_name="Doc", facets=[[[0, 0, 0]]])),
                                ("mesh_from_shape", dict(doc_name="Doc", obj_name="Box", linear_deflection=True)),
                                ("mesh_repair", dict(doc_name="Doc", obj_name="Mesh", max_hole_edges=-1)),
                                ("mesh_repair", dict(doc_name="Doc", obj_name="Mesh", orient_normals="yes")),
                                ("mesh_to_shape", dict(doc_name="Doc", obj_name="Mesh", target="anything"))]:
            with self.subTest(tool=tool), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, arguments))
                call.assert_not_called()

    def test_stage11a_draft_schemas_forwarding_and_errors(self):
        spec = server.DraftRectangle(kind="rectangle", length=40, width=20)
        with patch.object(app._conn, "call_function", return_value={"reference": {"document": "Doc", "object": "Rectangle"}}) as call:
            response = server.draft_create_element("Doc", spec)
            self.assertEqual(response.status, "success")
            call.assert_called_once_with("freecad_ai_bridge.draft_ops", "create_element",
                doc_name="Doc", spec=spec.model_dump(), name="DraftElement")
        for spec in [dict(kind="rectangle", length=40), dict(kind="circle", radius=0),
                     dict(kind="line", points=[[0, 0, 0]]), dict(kind="text", text=[]),
                     dict(kind="label", text=["Label"]), dict(kind="circle", radius=5, code="print(1)"),
                     dict(kind="circle", radius=True), dict(kind="circle", radius=float("nan"))]:
            with self.subTest(spec=spec), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool("draft_create_element", dict(doc_name="Doc", spec=spec)))
                call.assert_not_called()
        for spec in [dict(kind="ortho_array", counts=[0, 3, 1], spacing=[1, 1, 0]),
                     dict(kind="polar_array", count=True, axis=[0, 0, 1], center=[0, 0, 0])]:
            with self.subTest(spec=spec), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool("draft_create_array", dict(doc_name="Doc", base_name="Box", spec=spec)))
                call.assert_not_called()
        with patch.object(app._conn, "call_function", side_effect=FreeCADRemoteError(
                "Source removed", "draft_reference_lost", {"state": "unchanged"})):
            self.assertEqual(server.draft_inspect("Doc", "Array").error.code, "draft_reference_lost")

    def test_stage10b_schemas_forwarding(self):
        selection = server.DrawingSelection(document="Doc", object="View", revision="session:1", subelement="Edge0")
        with patch.object(app._conn, "call_function", return_value={}) as call:
            server.techdraw_create_dimension("Doc", "Page", "diameter", [selection], 80, 100)
            call.assert_called_once_with("freecad_ai_bridge.techdraw_ops", "create_dimension", doc_name="Doc",
                page_name="Page", kind="diameter", selections=[selection.model_dump()], x=80, y=100, name="Dimension")
        for tool, arguments in [
            ("techdraw_create_dimension", dict(doc_name="Doc", page_name="Page", kind="text", selections=[selection.model_dump()], x=1, y=1)),
            ("techdraw_create_detail", dict(doc_name="Doc", page_name="Page", base_view="View", anchor=[0], radius=1, x=1, y=1)),
            ("techdraw_create_annotation", dict(doc_name="Doc", page_name="Page", text=[], x=1, y=1)),
            ("techdraw_create_leader", dict(doc_name="Doc", page_name="Page", view_name="View", points=[[0, 0]]))]:
            with self.subTest(tool=tool), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, arguments))
                call.assert_not_called()

    def test_m4a_bom_table_schema_and_forwarding(self):
        with patch.object(app._conn, "call_function", return_value={
                "reference": {"document": "Doc", "object": "BOMTable"}, "warnings": ["w"]}) as call:
            response = server.techdraw_create_bom_table("Doc", "Page", "BOM", 300, 60)
            self.assertEqual((response.status, response.warnings), ("success", ["w"]))
            call.assert_called_once_with("freecad_ai_bridge.techdraw_ops", "create_bom_table", doc_name="Doc", page_name="Page",
                                         bom_name="BOM", x=300, y=60, row_height=7.0, line_width=0.35, refresh=True,
                                         name="BOMTable")
        with patch.object(app._conn, "call_function", return_value={}) as call:
            asyncio.run(server.mcp.call_tool("techdraw_create_bom_table", dict(
                doc_name="Doc", page_name="Page", bom_name="Sheet", x=1, y=2, cell_range="A1:AB12", row_height=5,
                text_size=2.5, line_width=0.18, refresh=False, name="T")))
            call.assert_called_once_with("freecad_ai_bridge.techdraw_ops", "create_bom_table", doc_name="Doc", page_name="Page",
                                         bom_name="Sheet", x=1, y=2, cell_range="A1:AB12", row_height=5, text_size=2.5,
                                         line_width=0.18, refresh=False, name="T")
        base = dict(doc_name="Doc", page_name="Page", bom_name="BOM", x=1, y=1)
        for arguments in (dict(base, cell_range="A1"), dict(base, cell_range="a1:b2"), dict(base, cell_range="A0:B2"),
                          dict(base, cell_range="AAA1:B2"), dict(base, row_height=1.9), dict(base, row_height=30.1),
                          dict(base, text_size=0.09), dict(base, line_width=0.04), dict(base, line_width=5.1),
                          dict(base, refresh="yes"), dict(base, bom_name=" "), {k: v for k, v in base.items() if k != "x"}):
            with self.subTest(arguments=arguments), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool("techdraw_create_bom_table", arguments))
                call.assert_not_called()

    def test_mass_exploded_and_study_schemas_and_forwarding(self):
        def forward(tool, arguments, module, function, **expected):
            with patch.object(app._conn, "call_function", return_value={}) as call:
                asyncio.run(server.mcp.call_tool(tool, arguments))
                call.assert_called_once_with(f"freecad_ai_bridge.{module}", function, **expected)

        def reject(tool, arguments):
            with self.subTest(tool=tool, arguments=arguments), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, arguments))
                call.assert_not_called()

        forward("get_mass_properties", dict(doc_name="D", obj_names=["A", "B"], density_kg_m3=7850, densities={"A": 2700}, combine=False),
                "geometry_ops", "get_mass_properties", doc_name="D", obj_names=["A", "B"], density_kg_m3=7850,
                densities={"A": 2700}, combine=False)
        forward("get_mass_properties", dict(doc_name="D", obj_names=["A"]), "geometry_ops", "get_mass_properties", doc_name="D",
                obj_names=["A"], density_kg_m3=None, densities=None, combine=True)
        for arguments in (dict(doc_name="D", obj_names=[]), dict(doc_name="D", obj_names=["A"] * 0), dict(doc_name="D", obj_names=[f"O{i}" for i in range(51)]),
                          dict(doc_name="D", obj_names=["A"], density_kg_m3=0), dict(doc_name="D", obj_names=["A"], density_kg_m3=30001),
                          dict(doc_name="D", obj_names=["A"], combine="yes"), dict(doc_name=" ", obj_names=["A"])):
            reject("get_mass_properties", arguments)

        forward("assembly_create_exploded_view", dict(doc_name="D", assembly_name="Asm"), "assembly_ops", "create_exploded_view",
                doc_name="D", assembly_name="Asm", mode="radial", factor=0.5, distance=30.0, name="Exploded")  # None arguments are dropped by _assembly_call
        forward("assembly_create_exploded_view", dict(doc_name="D", assembly_name="Asm", mode="manual", offsets={"L": [0, 0, 5]}, name="E2"),
                "assembly_ops", "create_exploded_view", doc_name="D", assembly_name="Asm", mode="manual", factor=0.5, distance=30.0,
                offsets={"L": [0, 0, 5]}, name="E2")
        forward("assembly_update_exploded_view", dict(doc_name="D", exploded_name="E"), "assembly_ops", "update_exploded_view",
                doc_name="D", exploded_name="E")
        base = dict(doc_name="D", assembly_name="Asm")
        for arguments in (dict(base, mode="spiral"), dict(base, factor=0), dict(base, factor=11), dict(base, distance=0), dict(base, axis=[1, 0]),
                          dict(base, offsets={"L": [1, 2]}), dict(base, name=" "), dict(base, factor=float("nan"))):
            reject("assembly_create_exploded_view", arguments)
        reject("assembly_update_exploded_view", dict(doc_name="D", exploded_name=" "))

        parameters = [dict(object="Params", alias="w", values=[10, 20.5, "30 mm"]), dict(object="Pin", property="Radius", values=[1], label="r")]
        outputs = [dict(object="Block", metric="volume_mm3"), dict(object="Block", property="Length", label="len")]
        forward("run_parameter_study", dict(doc_name="D", parameters=parameters, outputs=outputs, mode="zip", max_runs=10, apply_run=0),
                "document_ops", "run_parameter_study", doc_name="D", parameters=parameters, outputs=outputs, mode="zip", max_runs=10, apply_run=0)
        forward("run_parameter_study", dict(doc_name="D", parameters=parameters[:1], outputs=outputs[:1]), "document_ops", "run_parameter_study",
                doc_name="D", parameters=parameters[:1], outputs=outputs[:1], mode="grid", max_runs=100, apply_run=None)
        one = dict(object="P", property="X", values=[1])
        out = dict(object="B", metric="volume_mm3")
        for arguments in (dict(doc_name="D", parameters=[], outputs=[out]), dict(doc_name="D", parameters=[one], outputs=[]),
                          dict(doc_name="D", parameters=[one] * 9, outputs=[out]), dict(doc_name="D", parameters=[dict(one, values=[])], outputs=[out]),
                          dict(doc_name="D", parameters=[dict(one, extra=1)], outputs=[out]), dict(doc_name="D", parameters=[one], outputs=[dict(object="B", metric="mass")]),
                          dict(doc_name="D", parameters=[dict(one, cell="b2")], outputs=[out]), dict(doc_name="D", parameters=[one], outputs=[out], mode="diagonal"),
                          dict(doc_name="D", parameters=[one], outputs=[out], max_runs=0), dict(doc_name="D", parameters=[one], outputs=[out], max_runs=201),
                          dict(doc_name="D", parameters=[one], outputs=[out], apply_run=-1), dict(doc_name="D", parameters=[dict(one, values=[True])], outputs=[out])):
            reject("run_parameter_study", arguments)

    def test_surface_shapebinder_prompts_and_resources(self):
        def forward(tool, arguments, module, function, **expected):
            with patch.object(app._conn, "call_function", return_value={}) as call:
                asyncio.run(server.mcp.call_tool(tool, arguments))
                call.assert_called_once_with(f"freecad_ai_bridge.{module}", function, **expected)

        def reject(tool, arguments):
            with self.subTest(tool=tool, arguments=arguments), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, arguments))
                call.assert_not_called()

        src = [{"obj_name": "W", "edges": ["Edge1", "Edge2", "Edge3"]}]
        forward("part_surface", dict(kind="geom_fill", sources=src, doc_name="D"), "part_ops", "create_surface", kind="geom_fill", sources=src,
                fill_type="Stretched", extend_ratio=0.0, name="Surface", doc_name="D", tangent=False)
        forward("part_surface", dict(kind="extend", sources=[{"obj_name": "S", "faces": ["Face1"]}], extend_ratio=0.5, name="E", doc_name="D"),
                "part_ops", "create_surface", kind="extend", sources=[{"obj_name": "S", "faces": ["Face1"]}], fill_type="Stretched",
                extend_ratio=0.5, name="E", doc_name="D", tangent=False)
        for arguments in (dict(kind="spiral", sources=src), dict(kind="filling", sources=[]), dict(kind="geom_fill", sources=src, fill_type="Round"),
                          dict(kind="extend", sources=src, extend_ratio=-1), dict(kind="extend", sources=src, extend_ratio=6)):
            reject("part_surface", dict(arguments, doc_name="D"))
        forward("partdesign_shapebinder", dict(body_name="B", sources=[{"obj_name": "Box", "subelements": ["Face1"]}], doc_name="D"), "partdesign_ops",
                "create_shapebinder", body_name="B", sources=[{"obj_name": "Box", "subelements": ["Face1"]}], bind_mode="Synchronized",
                fuse=False, make_face=True, refine=True, name="ShapeBinder", doc_name="D")
        for arguments in (dict(body_name="B", sources=[]), dict(body_name="B", sources=[{"obj_name": "Box"}], bind_mode="Linked"),
                          dict(body_name="B", sources=[{"obj_name": "Box"}], fuse="yes")):
            reject("partdesign_shapebinder", dict(arguments, doc_name="D"))

        async def listing():
            return ([prompt.name for prompt in await server.mcp.list_prompts()], [str(item.uri) for item in await server.mcp.list_resources()])
        prompts, resources = asyncio.run(listing())
        self.assertEqual(sorted(prompts), ["freecad_workflow", "review_model"])
        self.assertEqual(sorted(resources), ["freecad://guide/errors", "freecad://guide/toolsets", "freecad://guide/workflows"])
        text = asyncio.run(server.mcp.get_prompt("freecad_workflow", {"topic": "assembly"})).messages[0].content.text
        self.assertIn("assembly_create_exploded_view", text)
        with self.assertRaises(Exception):
            asyncio.run(server.mcp.get_prompt("freecad_workflow", {"topic": "cooking"}))
        self.assertIn("transaction", asyncio.run(server.mcp.read_resource("freecad://guide/errors"))[0].content)

    def test_m4b_balloon_schemas_and_forwarding(self):
        with patch.object(app._conn, "call_function", return_value={
                "reference": {"document": "Doc", "object": "View"}, "warnings": ["w"]}) as call:
            response = server.techdraw_create_balloons("Doc", "Page", "View", "BOM")
            self.assertEqual((response.status, response.warnings), ("success", ["w"]))
            call.assert_called_once_with("freecad_ai_bridge.techdraw_ops", "create_balloons", doc_name="Doc", page_name="Page",
                                         view_name="View", bom_name="BOM", level="top", shape="Circular", end_type="Dot", shape_scale=1.0,
                                         refresh=True, name="Balloon")
        with patch.object(app._conn, "call_function", return_value={}) as call:
            asyncio.run(server.mcp.call_tool("techdraw_create_balloons", dict(
                doc_name="Doc", page_name="Page", view_name="V", bom_name="B", items=["1", "2"], assembly_name="Asm", level="detail",
                positions={"1": [10, 20]}, anchors={"2": [1, 2, 3]}, shape="Hexagon", end_type="Tick", shape_scale=2,
                refresh=False, name="N")))
            call.assert_called_once_with("freecad_ai_bridge.techdraw_ops", "create_balloons", doc_name="Doc", page_name="Page",
                                         view_name="V", bom_name="B", items=["1", "2"], assembly_name="Asm", level="detail",
                                         positions={"1": [10, 20]}, anchors={"2": [1, 2, 3]}, shape="Hexagon", end_type="Tick",
                                         shape_scale=2, refresh=False, name="N")
        with patch.object(app._conn, "call_function", return_value={}) as call:
            server.techdraw_update_bom_annotations("Doc", "Page", "BOM", relayout=True)
            call.assert_called_once_with("freecad_ai_bridge.techdraw_ops", "update_bom_annotations", doc_name="Doc",
                                         page_name="Page", bom_name="BOM", refresh=True, relayout=True)
        base = dict(doc_name="Doc", page_name="Page", view_name="V", bom_name="B")
        for arguments in (dict(base, items=[]), dict(base, items=[1]), dict(base, items=["1"] * 101), dict(base, shape="Star"), dict(base, level="all"),
                          dict(base, end_type="Arrow"), dict(base, shape_scale=0.19), dict(base, shape_scale=5.1),
                          dict(base, refresh="yes"), dict(base, positions={"1": [1]}), dict(base, anchors={"1": [1, 2]}),
                          dict(base, positions={"1": [float("inf"), 1]}), {k: v for k, v in base.items() if k != "view_name"}):
            with self.subTest(arguments=arguments), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool("techdraw_create_balloons", arguments))
                call.assert_not_called()
        for arguments in (dict(doc_name="Doc", page_name="Page", bom_name="B", relayout="yes"),
                          dict(doc_name="Doc", page_name="Page", bom_name=" "), dict(doc_name="Doc", page_name="Page")):
            with self.subTest(arguments=arguments), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool("techdraw_update_bom_annotations", arguments))
                call.assert_not_called()

    def test_stage10a_schemas_forwarding_and_errors(self):
        with patch.object(app._conn, "call_function", return_value={
                "reference": {"document": "Doc", "object": "Page"}, "paper_mm": [297, 212]}) as call:
            response = server.techdraw_create_page("Doc", "ISO/A4_Landscape_TD.svg")
            self.assertEqual(response.status, "success")
            call.assert_called_once_with("freecad_ai_bridge.techdraw_ops", "create_page",
                                         doc_name="Doc", template="ISO/A4_Landscape_TD.svg", name="Page",
                                         keep_sample_texts=False)
        with patch.object(app._conn, "call_function", return_value={}) as call:
            server.techdraw_set_layout("Doc", "Page", texts={"TITLE": "Drawing"})
            call.assert_called_once_with("freecad_ai_bridge.techdraw_ops", "set_layout",
                                         doc_name="Doc", page_name="Page", texts={"TITLE": "Drawing"})
        for tool, arguments in [
            ("techdraw_create_page", {"doc_name": " ", "template": "test.svg"}),
            ("techdraw_create_view", {"doc_name": "Doc", "page_name": "Page", "source_names": [],
                                     "direction": [0, 0, 1], "x": 10, "y": 10}),
            ("techdraw_create_view", {"doc_name": "Doc", "page_name": "Page", "source_names": ["Box"],
                                     "direction": [0, 1], "x": 10, "y": 10}),
            ("techdraw_set_layout", {"doc_name": "Doc", "page_name": "Page", "scale": 0}),
            ("techdraw_export_page", {"doc_name": "Doc", "page_name": "Page", "path": "test.pdf",
                                     "format": "png"}),
            ("techdraw_export_page", {"doc_name": "Doc", "page_name": "Page", "path": "test.pdf",
                                     "format": "pdf", "overwrite": "yes"}),
        ]:
            with self.subTest(tool=tool), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, arguments))
                call.assert_not_called()
        with patch.object(app._conn, "call_function", side_effect=FreeCADRemoteError(
                "Source removed", "drawing_reference_lost", {"state": "unchanged"})):
            response = server.techdraw_inspect_page("Doc", "Page")
            self.assertEqual(response.error.code, "drawing_reference_lost")

    def test_stage12b_techdraw_bounds_schemas(self):
        """12b-5: scale 0.001..1000, text size 0.1..100 mm and leader points within +-1000 mm are schema limits."""
        selection = {"document": "Doc", "object": "View", "revision": "session:1", "subelement": "Edge0"}
        base = dict(doc_name="Doc", page_name="Page")
        view = dict(base, source_names=["Box"], direction=[0, 0, 1], x=10, y=10)
        for tool, arguments in [
                ("techdraw_create_view", dict(view, scale=0.0009)), ("techdraw_create_view", dict(view, scale=1000.1)),
                ("techdraw_create_projection_group", dict(view, scale=1e9)), ("techdraw_create_projection_group", dict(view, scale=1e-9)),
                ("techdraw_create_section", dict(base, base_view="V", origin=[0, 0, 0], normal=[1, 0, 0], x=1, y=1, scale=1001)),
                ("techdraw_create_detail", dict(base, base_view="V", anchor=[0, 0], radius=1, x=1, y=1, scale=0.0001)),
                ("techdraw_set_layout", dict(base, scale=1e9)), ("techdraw_set_layout", dict(base, scale=0.0009)),
                ("techdraw_create_annotation", dict(base, text=["a"], x=1, y=1, size=0.09)),
                ("techdraw_create_annotation", dict(base, text=["a"], x=1, y=1, size=100.1)),
                ("techdraw_create_leader", dict(base, view_name="V", points=[[0, 0], [1000.1, 0]])),
                ("techdraw_create_leader", dict(base, view_name="V", points=[[0, -1000.1], [0, 0]])),
                ("techdraw_create_dimension", dict(base, kind="length", selections=[selection] * 33, x=1, y=1))]:
            with self.subTest(tool=tool, arguments=arguments), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, arguments))
                call.assert_not_called()
        for tool, arguments in [
                ("techdraw_create_view", dict(view, scale=0.001)), ("techdraw_create_view", dict(view, scale=1000)),
                ("techdraw_create_annotation", dict(base, text=["a"], x=1, y=1, size=0.1)),
                ("techdraw_create_annotation", dict(base, text=["a"], x=1, y=1, size=100)),
                ("techdraw_create_leader", dict(base, view_name="V", points=[[-1000, -1000], [1000, 1000]]))]:
            with self.subTest(tool=tool, arguments=arguments), patch.object(app._conn, "call_function", return_value={}) as call:
                asyncio.run(server.mcp.call_tool(tool, arguments))
                call.assert_called_once()

    def test_stage12b_core_geometry_filter_coordinates_are_bounded(self):
        """12b-5: filter coordinates and directions are limited to |value| <= 1e9 before any RPC."""
        for filters in ({"position": [1e9 + 1, 0, 0]}, {"position": [1e300, 0, 0]}, {"normal": [0, 0, 1e10]},
                        {"axis": [-1e9 - 1, 0, 0]}, {"bbox": {"min": [0, 0, 0], "max": [0, 0, 1e12]}}):
            with self.subTest(filters=filters), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool("list_subelements", dict(doc_name="Doc", obj_name="Box", kind="edge", filters=filters)))
                call.assert_not_called()
        with patch.object(app._conn, "call_function", return_value={"items": [], "total": 0, "reference": {"document": "Doc", "object": "Box"}}) as call:
            asyncio.run(server.mcp.call_tool("list_subelements", dict(doc_name="Doc", obj_name="Box", kind="edge",
                                                                       filters={"position": [1e9, -1e9, 0]})))
            call.assert_called_once()

    def test_techdraw_scrub_edges_schema_forwarding_and_errors(self):
        selection = {"document": "Doc", "object": "Box", "revision": "session:1", "subelement": "Edge1"}
        result = {"name": "ScrubbedEdges", "reference": {"document": "Doc", "object": "ScrubbedEdges"},
                  "input_edges": 2, "output_edges": 1, "parametric": False}
        with patch.object(app._conn, "call_function", return_value=result) as call:
            response = server.techdraw_scrub_edges("Doc", [server.SubelementSelection(**selection)] * 2)
            self.assertEqual(response.status, "success")
            self.assertEqual(response.data["output_edges"], 1)
            call.assert_called_once_with("freecad_ai_bridge.part_ops", "scrub_edges", doc_name="Doc",
                                         edges=[selection, selection], name="ScrubbedEdges")
        for arguments in [{"doc_name": "Doc", "edges": []},
                          {"doc_name": " ", "edges": [selection]},
                          {"doc_name": "Doc", "edges": [selection] * 257},
                          {"doc_name": "Doc", "edges": ["Edge1"]}]:
            with self.subTest(arguments=arguments), patch.object(server, "_call") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool("techdraw_scrub_edges", arguments))
                call.assert_not_called()
        with patch.object(app._conn, "call_function", side_effect=FreeCADRemoteError(
                "Not available", "unsupported_feature", {"state": "unchanged"})):
            response = server.techdraw_scrub_edges("Doc", [server.SubelementSelection(**selection)])
            self.assertEqual(response.error.code, "unsupported_feature")

    def test_stage9_assembly_schemas_and_forwarding(self):
        with patch.object(app._conn, "call_function", return_value={
                "reference": {"document": "AsmDoc", "object": "Assembly"}, "name": "Assembly"}) as call:
            response = server.assembly_create("AsmDoc")
            self.assertEqual(response.status, "success")
            call.assert_called_once_with("freecad_ai_bridge.assembly_ops", "create_assembly",
                                         doc_name="AsmDoc", name="Assembly")
        with patch.object(app._conn, "call_function", return_value={
                "reference": {"document": "AsmDoc", "object": "Joint"}, "joint_type": "Revolute"}) as call:
            response = server.assembly_create_joint(
                "AsmDoc", "Assembly", "revolute", "Base", "Arm", angle_min=-90, angle_max=90)
            self.assertEqual(response.data["joint_type"], "Revolute")
            self.assertEqual(call.call_args.args, ("freecad_ai_bridge.assembly_ops", "create_joint"))
            self.assertEqual(call.call_args.kwargs["joint_type"], "revolute")
            self.assertEqual(call.call_args.kwargs["angle_min"], -90)
        for tool, arguments in [
            ("assembly_create", {"doc_name": ""}),
            ("assembly_add_component", {"doc_name": "Doc", "assembly_name": "Assembly",
                                        "source_document": "Source", "source_object": "Part", "position": [0, 0]}),
            ("assembly_create_joint", {"doc_name": "Doc", "assembly_name": "Assembly",
                                       "joint_type": "hinge", "component1": "A", "component2": "B"}),
            ("assembly_set_component_pose", {"doc_name": "Doc", "assembly_name": "Assembly",
                                             "component_name": "A", "position": [0, 0, 0],
                                             "rotation": [0, 0, 0], "solve": "yes"}),
            ("assembly_check_collisions", {"doc_name": "Doc", "assembly_name": "Assembly",
                                           "volume_tolerance": -1}),
        ]:
            with self.subTest(tool=tool), patch.object(server, "_call") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, arguments))
                call.assert_not_called()

    def test_properties_and_bom_schemas_and_forwarding(self):
        reply = {"reference": {"document": "Doc", "object": "Box"}}
        with patch.object(app._conn, "call_function", return_value=reply) as call:
            self.assertEqual(server.add_properties("Doc", "Box", [server.PropertyDefinition(
                name="PartNumber", type="string", group="Procurement")], preset="procurement").status, "success")
            call.assert_called_once_with("freecad_ai_bridge.document_ops", "add_properties", doc_name="Doc", obj_name="Box",
                properties=[{"name": "PartNumber", "type": "string", "group": "Procurement", "doc": ""}], preset="procurement")
        with patch.object(app._conn, "call_function", return_value=reply) as call:
            self.assertEqual(server.remove_properties("Doc", "Box", ["PartNumber"]).status, "success")
            call.assert_called_once_with("freecad_ai_bridge.document_ops", "remove_properties",
                doc_name="Doc", obj_name="Box", names=["PartNumber"])
        with patch.object(app._conn, "call_function", return_value=reply) as call:
            server.assembly_export_bom("Doc", "BOM", "C:/Temp/bom.csv", delimiter="semicolon", encoding="utf-8-sig", refresh=False)
            call.assert_called_once_with("freecad_ai_bridge.assembly_ops", "export_bom", doc_name="Doc", bom_name="BOM",
                path="C:/Temp/bom.csv", overwrite=False, refresh=False, delimiter="semicolon", encoding="utf-8-sig", format="csv")
        with patch.object(app._conn, "call_function", return_value=reply) as call:
            server.assembly_get_bom("Doc", "BOM")
            call.assert_called_once_with("freecad_ai_bridge.assembly_ops", "get_bom", doc_name="Doc", bom_name="BOM",
                refresh=True, offset=0, limit=200)
        with patch.object(app._conn, "call_function", return_value=reply) as call:
            server.assembly_create_bom("Doc", assembly_name="Assembly", columns=["Index", ".PartNumber"])
            call.assert_called_once_with("freecad_ai_bridge.assembly_ops", "create_bom", doc_name="Doc", name="BillOfMaterials",
                columns=["Index", ".PartNumber"], assembly_name="Assembly", detail_parts=True,
                detail_sub_assemblies=True, only_parts=False)
        for tool, arguments in [
            ("add_properties", dict(doc_name="Doc", obj_name="Box", properties=[])),
            ("add_properties", dict(doc_name="Doc", obj_name="Box", properties=[{"name": "1bad", "type": "string"}])),
            ("add_properties", dict(doc_name="Doc", obj_name="Box", properties=[{"name": "A", "type": "vector"}])),
            ("add_properties", dict(doc_name="Doc", obj_name="Box", properties=[{"name": "A", "type": "string", "code": "x"}])),
            ("add_properties", dict(doc_name="Doc", obj_name="Box", preset="unknown")),
            ("remove_properties", dict(doc_name="Doc", obj_name="Box", names=[])),
            ("assembly_get_bom", dict(doc_name="Doc", bom_name="BOM", refresh="yes")),
            ("assembly_get_bom", dict(doc_name="Doc", bom_name="BOM", limit=0)),
            ("assembly_export_bom", dict(doc_name="Doc", bom_name="BOM", path="C:/Temp/bom.csv", delimiter="pipe")),
            ("assembly_export_bom", dict(doc_name="Doc", bom_name="BOM", path="C:/Temp/bom.csv", encoding="latin-1")),
            ("assembly_export_bom", dict(doc_name="Doc", bom_name="BOM", path="C:/Temp/bom.csv", overwrite="yes")),
            ("assembly_create_bom", dict(doc_name="Doc", columns=[])),
        ]:
            with self.subTest(tool=tool, arguments=arguments), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, arguments))
                call.assert_not_called()

    def test_bulk_json_and_procurement_schemas_and_forwarding(self):
        reply = {"reference": {"document": "Doc", "object": "BOM"}}
        with patch.object(app._conn, "call_function", return_value=reply) as call:
            server.set_properties_bulk("Doc", [server.PropertyAssignment(obj_name="A", values={"PartNumber": "1"}),
                                               server.PropertyAssignment(obj_name="B", values={"Length": {"value": 5, "unit": "mm"}})])
            call.assert_called_once_with("freecad_ai_bridge.document_ops", "set_properties_bulk", doc_name="Doc",
                items=[{"obj_name": "A", "values": {"PartNumber": "1"}}, {"obj_name": "B", "values": {"Length": {"value": 5, "unit": "mm"}}}])
        with patch.object(app._conn, "call_function", return_value=reply) as call:
            server.assembly_export_bom("Doc", "BOM", "C:/Temp/bom.json", format="json")
            call.assert_called_once_with("freecad_ai_bridge.assembly_ops", "export_bom", doc_name="Doc", bom_name="BOM",
                path="C:/Temp/bom.json", overwrite=False, refresh=True, delimiter="comma", encoding="utf-8", format="json")
        with patch.object(app._conn, "call_function", return_value=reply) as call:
            server.assembly_export_bom("Doc", "BOM", "C:/Temp/bom.xlsx", format="xlsx")
            call.assert_called_once_with("freecad_ai_bridge.assembly_ops", "export_bom", doc_name="Doc", bom_name="BOM",
                path="C:/Temp/bom.xlsx", overwrite=False, refresh=True, delimiter="comma", encoding="utf-8", format="xlsx")
        for function, arguments, expected in (
                (server.procurement_check_bom, ("Doc", "BOM"), ("check_bom", dict(required=None, refresh=True, missing_markers=None))),
                (server.procurement_summarize_bom, ("Doc", "BOM", [".UnitCost"], ".Currency"),
                 ("summarize_bom", dict(value_columns=[".UnitCost"], group_by=".Currency", refresh=True))),
                (server.procurement_bom_to_spreadsheet, ("Doc", "BOM"),
                 ("bom_to_spreadsheet", dict(sheet_name="BOMSheet", overwrite=False, refresh=True)))):
            with self.subTest(function=function.__name__), patch.object(app._conn, "call_function", return_value=reply) as call:
                self.assertEqual(function(*arguments).status, "success")
                name, keywords = expected
                call.assert_called_once_with("freecad_ai_bridge.assembly_ops", name, doc_name="Doc", bom_name="BOM",
                    **{key: value for key, value in keywords.items() if value is not None})
        for tool, arguments in [
            ("set_properties_bulk", dict(doc_name="Doc", items=[])),
            ("set_properties_bulk", dict(doc_name="Doc", items=[{"obj_name": "A", "values": {}}])),
            ("set_properties_bulk", dict(doc_name="Doc", items=[{"obj_name": "A", "values": {"X": 1}, "code": "x"}])),
            ("assembly_export_bom", dict(doc_name="Doc", bom_name="BOM", path="C:/Temp/bom.csv", format="pdf")),
            ("procurement_check_bom", dict(doc_name="Doc", bom_name="BOM", required=[])),
            ("procurement_summarize_bom", dict(doc_name="Doc", bom_name="BOM", value_columns=[])),
            ("procurement_summarize_bom", dict(doc_name="Doc", bom_name="BOM", refresh="yes")),
            ("procurement_bom_to_spreadsheet", dict(doc_name="Doc", bom_name="BOM", overwrite="yes")),
        ]:
            with self.subTest(tool=tool, arguments=arguments), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, arguments))
                call.assert_not_called()

    def test_procurement_tools_appear_only_with_opt_in_toolset(self):
        code = ("import asyncio; from freecad_mcp import server; "
                "print(sorted(t.name for t in asyncio.run(server.mcp.list_tools()) if t.name.startswith('procurement_')), "
                "len(asyncio.run(server.mcp.list_tools())))")
        tools = "['procurement_bom_to_spreadsheet', 'procurement_check_bom', 'procurement_summarize_bom']"
        for toolsets, expected in (("all,procurement", tools + " 236"), ("all", "[] 233"), ("all,bim,fem,procurement", tools + " 274")):
            with self.subTest(toolsets=toolsets):
                done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120,
                                      env={**os.environ, "FREECAD_MCP_TOOLSETS": toolsets, "PYTHONPATH": str(ROOT / "src")})
                self.assertEqual(done.stdout.strip(), expected, done.stderr)

    def test_stage8_job_schemas_and_forwarding(self):
        step = server.BatchStep(id="box", operation="part_box", doc_name="Doc",
                                arguments={"length": 1, "width": 1, "height": 1})
        with patch.object(app._conn, "start_job", return_value={
                "job_id": "00000000-0000-4000-8000-000000000001", "status": "queued"}) as start:
            response = server.start_batch_job([step])
            self.assertEqual(response.data["status"], "queued")
            start.assert_called_once_with(
                "freecad_ai_bridge.operations", "execute_batch",
                steps=[step.model_dump()], atomic=True, preview=False)
        with patch.object(app._conn, "get_job", return_value={"status": "succeeded", "warnings": []}) as get:
            response = server.get_job("00000000-0000-4000-8000-000000000001")
            self.assertEqual(response.data["status"], "succeeded")
            get.assert_called_once()
        for tool, arguments in [
            ("start_batch_job", {"steps": []}),
            ("start_batch_job", {"steps": [step.model_dump()], "atomic": "yes"}),
            ("get_job", {"job_id": "not-a-job"}),
            ("cancel_job", {"job_id": "00000000-0000-0000-0000-000000000000"}),
        ]:
            with self.subTest(tool=tool), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, arguments))
                call.assert_not_called()

    def test_stage8_paginated_object_overview(self):
        result = {"reference": {"document": "Doc"}, "offset": 10, "limit": 5,
                  "total": 20, "has_more": True, "objects": []}
        with patch.object(server, "_call", return_value=result) as call:
            response = server.list_objects_page("Doc", offset=10, limit=5)
            self.assertTrue(response.data["has_more"])
            call.assert_called_once_with("freecad_ai_bridge.operations", "list_objects_page",
                                         doc_name="Doc", offset=10, limit=5)
        for arguments in [{"doc_name": "Doc", "offset": -1},
                          {"doc_name": "Doc", "limit": 0},
                          {"doc_name": "Doc", "limit": 257}]:
            with self.subTest(arguments=arguments), patch.object(server, "_call") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool("list_objects_page", arguments))
                call.assert_not_called()

    def test_stage7a_schemas_and_forwarding(self):
        for tool, arguments in [
            ("part_wire", {"obj_name": "Box", "edges": []}),
            ("part_shell", {"face_names": []}),
            ("part_loft", {"section_names": ["OnlyOne"]}),
            ("part_sweep", {"profile_name": "Profile", "path_name": "Path", "transition": "unknown"}),
        ]:
            with self.subTest(tool=tool), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, {"doc_name": "Doc", **arguments}))
                call.assert_not_called()
        with patch.object(app._conn, "call_function", return_value={"name": "Extrusion"}) as call:
            result = server.part_extrude("Doc", "Face", 0, 0, 10).data
            self.assertEqual(result["name"], "Extrusion")
            call.assert_called_once_with(
                "freecad_ai_bridge.part_ops", "extrude", obj_name="Face",
                vector_x=0, vector_y=0, vector_z=10, solid=True,
                name="Extrusion", doc_name="Doc")

    def test_stage7b_schemas_and_forwarding(self):
        for tool, arguments in [
            ("part_offset_2d", {"obj_name": "Wire", "distance": 1, "join": "unknown"}),
            ("part_offset_shape", {"obj_name": "Solid", "distance": 1, "join": "unknown"}),
            ("part_sew", {"face_names": []}),
        ]:
            with self.subTest(tool=tool), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, {"doc_name": "Doc", **arguments}))
                call.assert_not_called()
        with patch.object(app._conn, "call_function", return_value={"name": "Split", "num_parts": 2}) as call:
            result = server.part_split("Doc", "Box", plane_origin=[5, 0, 0], plane_normal=[1, 0, 0]).data
            self.assertEqual(result["num_parts"], 2)
            call.assert_called_once_with(
                "freecad_ai_bridge.part_ops", "split_shape", obj_name="Box",
                plane_origin=[5, 0, 0], plane_normal=[1, 0, 0],
                name="Split", doc_name="Doc")

    def test_stage12b_part_schemas_reject_before_forwarding(self):
        selection = {"document": "Doc", "object": "Box", "revision": "r:1", "subelement": "Edge1"}
        for tool, arguments in [
            ("part_box", {"length": 0, "width": 1, "height": 1}),
            ("part_cylinder", {"radius": 1, "height": 1, "angle": 0}),
            ("part_cylinder", {"radius": 1, "height": 1, "angle": 361}),
            ("part_cone", {"radius1": -1, "radius2": 0, "height": 1}),
            ("part_torus", {"radius1": 1, "radius2": 0}),
            ("part_sphere", {"radius": -2}),
            ("boolean_fuse", {"obj_names": ["Only"]}),
            ("boolean_common", {"obj_names": ["Only"]}),
            ("part_fillet", {"obj_name": "Box", "edges": ["Edge1"], "radius": 1}),
            ("part_fillet", {"obj_name": "Box", "edges": [1], "radius": 1}),
            ("part_fillet", {"obj_name": "Box", "edges": [], "radius": 1}),
            ("part_fillet", {"obj_name": "Box", "edges": [selection], "radius": 0}),
            ("part_chamfer", {"obj_name": "Box", "edges": [selection], "size": -1}),
            ("scale_object", {"obj_name": "Box", "factor": 0}),
            ("scale_object", {"obj_name": "Box", "factor": 1e6 + 1}),
            ("part_sweep", {"profile_name": "P", "path_name": "Q", "transition": "round_corner"}),
        ]:
            with self.subTest(tool=tool, arguments=arguments), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, {"doc_name": "Doc", **arguments}))
                call.assert_not_called()
        with patch.object(app._conn, "call_function", return_value={"name": "Fillet"}) as call:
            server.part_fillet("Doc", "Box", 2, [server.SubelementSelection(**selection)])
            call.assert_called_once_with("freecad_ai_bridge.part_ops", "part_fillet", obj_name="Box",
                                         edges=[selection], radius=2, name="Fillet", doc_name="Doc")
        schemas = {tool.name: tool.input_schema for tool in asyncio.run(server.mcp.list_tools())}
        self.assertEqual(schemas["part_cylinder"]["properties"]["angle"]["maximum"], 360)
        self.assertEqual(schemas["part_cylinder"]["properties"]["radius"]["x-unit"], "mm")
        self.assertEqual(schemas["part_sweep"]["properties"]["transition"]["enum"],
                         ["transformed", "right_corner", "round"])

    def test_part_additions_schemas_and_forwarding(self):
        wedge = dict(x_min=0, x_max=10, y_min=0, y_max=10, z_min=0, z_max=10, x2_min=2, x2_max=8, z2_min=2, z2_max=8)
        for tool, arguments in [
            ("part_wedge", {key: value for key, value in wedge.items() if key != "z2_max"}),
            ("part_wedge", {**wedge, "x_min": "a"}),
            ("part_helix", {"pitch": 0, "height": 1, "radius": 1}),
            ("part_helix", {"pitch": 1, "height": 0, "radius": 1}),
            ("part_helix", {"pitch": 1, "height": 1, "radius": 1, "angle": 81}),
            ("part_helix", {"pitch": 1, "height": 1, "radius": 1, "left_handed": "yes"}),
            ("part_shapestring", {"text": "", "height": 5}),
            ("part_shapestring", {"text": "   ", "height": 5}),
            ("part_shapestring", {"text": "A" * 201, "height": 5}),
            ("part_shapestring", {"text": "A", "height": 0}),
            ("compare_document_state", {"doc_name": "Doc"}),
            ("compare_document_state", {"doc_name": "Doc", "path": ""}),
            ("compare_document_state", {"doc_name": "Doc", "path": "a.FCStd", "relative_tolerance": -1}),
            ("compare_document_state", {"doc_name": "Doc", "path": "a.FCStd", "length_tolerance_mm": True}),
            ("compare_document_state", {"doc_name": "Doc", "path": "a.FCStd", "density_kg_m3": 0}),
            ("compare_document_state", {"doc_name": "Doc", "path": "a.FCStd", "limit": 0}),
            ("compare_document_state", {"doc_name": "Doc", "path": "a.FCStd", "object_names": []}),
        ]:
            with self.subTest(tool=tool, arguments=arguments), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, {"doc_name": "Doc", **arguments}))
                call.assert_not_called()
        with patch.object(app._conn, "call_function", return_value={"name": "Wedge"}) as call:
            server.part_wedge(**wedge, doc_name="Doc")
            call.assert_called_once_with("freecad_ai_bridge.part_ops", "make_wedge", **wedge, x=0, y=0, z=0,
                                         name="Wedge", doc_name="Doc")
        with patch.object(app._conn, "call_function", return_value={"name": "Helix"}) as call:
            server.part_helix("Doc", 5, 20, 3, left_handed=True)
            call.assert_called_once_with("freecad_ai_bridge.part_ops", "make_helix", pitch=5, height=20, radius=3, angle=0.0,
                                         left_handed=True, x=0, y=0, z=0, name="Helix", doc_name="Doc")
        with patch.object(app._conn, "call_function", return_value={"reference": {"document": "Doc"}, "matches": True}) as call:
            response = server.compare_document_state("Doc", "C:/x/a.FCStd")
            self.assertEqual(response.status, "success")
            call.assert_called_once_with("freecad_ai_bridge.lint_ops", "compare_document_state", doc_name="Doc",
                                         path="C:/x/a.FCStd", object_names=None, relative_tolerance=1e-6,
                                         length_tolerance_mm=1e-4, density_kg_m3=None, limit=200)
        schemas = {tool.name: tool.input_schema for tool in asyncio.run(server.mcp.list_tools())}
        self.assertEqual(schemas["part_wedge"]["properties"]["x2_max"]["x-unit"], "mm")
        self.assertEqual(sorted(schemas["part_wedge"]["required"]), sorted([*wedge, "doc_name"]))
        self.assertEqual(schemas["part_helix"]["properties"]["angle"]["maximum"], 80)
        self.assertEqual(schemas["part_shapestring"]["properties"]["text"]["maxLength"], 200)
        self.assertEqual(schemas["compare_document_state"]["required"], ["doc_name", "path"])

    def test_sketch_profile_schemas_and_forwarding(self):
        circle = {"kind": "circle", "diameter": 5}
        base = {"doc_name": "Doc", "sketch_name": "Sketch", "name": "Base", "profile": circle}
        for change in ({"doc_name": ""}, {"name": "1a"}, {"name": "a b"}, {"name": "x" * 65}, {"construction": "yes"},
                       *({"profile": profile} for profile in (
                           {"kind": "star"}, {"diameter": 5}, {"kind": "circle"}, dict(circle, diameter=0), dict(circle, diameter="5"),
                           dict(circle, diameter=True), dict(circle, diameter={"expression": ""}), dict(circle, diameter={"value": 1}),
                           dict(circle, width=1), dict(circle, position=[1]), dict(circle, position=[1, 2, 3]),
                           {"kind": "rectangle", "width": 5}, {"kind": "rectangle", "width": 5, "height": 5, "anchor": "top"},
                           {"kind": "slot", "center_distance": 5, "width": 2, "angle": 361},
                           {"kind": "hole_grid", "count_x": 101, "count_y": 1, "pitch_x": 9, "hole_diameter": 3},
                           {"kind": "hole_grid", "count_x": 2.0, "count_y": 1, "pitch_x": 9, "hole_diameter": 3},
                           {"kind": "bolt_circle", "count": 1, "pitch_diameter": 9, "hole_diameter": 3},
                           {"kind": "polygon", "sides": 2, "across_flats": 9}, {"kind": "polygon", "sides": 65, "across_flats": 9}))):
            with self.subTest(change=change), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool("sketch_add_profile", {**base, **change}))
                call.assert_not_called()
        for arguments in (base, {key: value for key, value in base.items() if key != "doc_name"}):
            if "doc_name" not in arguments:
                with self.assertRaises(Exception):  # no active-document default
                    asyncio.run(server.mcp.call_tool("sketch_add_profile", arguments))
        profile = {"kind": "rectangle", "width": {"expression": "Params.PlateWidth"}, "height": 20, "position": [0, {"expression": "Params.Y"}]}
        answer = {"name": "Sketch", "references": [{"document": "Doc", "object": "Sketch"}], "warnings": ["free"]}
        with patch.object(app._conn, "call_function", return_value=answer) as call:
            response = asyncio.run(server.mcp.call_tool("sketch_add_profile", {**base, "profile": profile}))
            self.assertEqual(response.structured_content["warnings"], ["free"])
            call.assert_called_once_with("freecad_ai_bridge.sketcher_ops", "add_profile", doc_name="Doc", sketch_name="Sketch", name="Base",
                                         profile={**profile, "anchor": "center"}, construction=False)
        with patch.object(app._conn, "call_function", side_effect=server.FreeCADRemoteError(
                "bad", code="invalid_expression", details={"message": "bad", "state": "rolled_back"})):
            response = server.sketch_add_profile("Doc", "Sketch", "Base", server.CircleProfile(kind="circle", diameter=5))
            self.assertEqual((response.status, response.error.code, response.error.state), ("error", "invalid_expression", "rolled_back"))

    def test_stage12b_draft_schemas_bound_sizes_and_coordinates(self):
        circle = {"kind": "circle", "radius": 1}
        for spec in (dict(circle, radius=1e-7), dict(circle, radius=1.01e8), dict(circle, radius=1e300),
                     dict(circle, position=[1e9 + 1, 0, 0]), dict(circle, position=[0, 1e300, 0]),
                     {"kind": "text", "text": ["x"], "size": 1.1e6},
                     {"kind": "label", "text": ["x"], "target_point": [1e300, 0, 0]},
                     {"kind": "arc", "radius": 1, "start_angle": 0, "end_angle": 361},
                     {"kind": "wire", "points": [[i, 0, 0] for i in range(257)]}):
            with self.subTest(spec=spec), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool("draft_create_element", {"doc_name": "Doc", "spec": spec}))
                call.assert_not_called()
        for spec in ({"kind": "ortho_array", "counts": [2, 1, 1], "spacing": [2e9, 0, 0]},
                     {"kind": "polar_array", "count": 3, "angle": 90, "center": [5e9, 0, 0], "axis": [0, 0, 1]}):
            with self.subTest(spec=spec), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool("draft_create_array",
                                                     {"doc_name": "Doc", "base_name": "B", "spec": spec}))
                call.assert_not_called()
        with patch.object(app._conn, "call_function",
                          return_value={"reference": {"document": "Doc", "object": "C"}}) as call:
            asyncio.run(server.mcp.call_tool("draft_create_element", {"doc_name": "Doc", "spec": dict(circle, radius=1e-6, position=[1e9, -1e9, 0])}))
            call.assert_called_once()

    def test_stage12b_mesh_exchange_schemas_bound_coordinates_and_tolerances(self):
        _triangle = [[0, 0, 0], [1, 0, 0], [0, 1, 0]]
        cases = (("mesh_create", {"facets": [[[1e6 + 1, 0, 0], [1, 0, 0], [0, 1, 0]]]}),
                 ("mesh_inspect", {"obj_name": "M", "area_tolerance": 1e13}),
                 ("mesh_from_shape", {"obj_name": "S", "linear_deflection": 1e-4}),
                 ("mesh_from_shape", {"obj_name": "S", "linear_deflection": 1e7}),
                 ("mesh_from_shape", {"obj_name": "S", "angular_deflection": 0.01}),
                 ("mesh_from_shape", {"obj_name": "S", "angular_deflection": 3.2}),
                 ("mesh_to_shape", {"obj_name": "M", "tolerance": 1e-7}),
                 ("mesh_to_shape", {"obj_name": "M", "tolerance": 101}),
                 ("exchange_export", {"obj_names": ["A"], "path": "C:/x.stl", "overwrite": False,
                                      "options": {"format": "stl", "encoding": "ascii", "linear_deflection": 1e-6}}),
                 ("exchange_export", {"obj_names": ["A"], "path": "C:/x.obj", "overwrite": False,
                                      "options": {"format": "obj", "angular_deflection": 0.001}}))
        for tool, arguments in cases:
            with self.subTest(tool=tool, arguments=arguments), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, {"doc_name": "Doc", **arguments}))
                call.assert_not_called()
        accepted = (("mesh_create", {"facets": [[[1e6, -1e6, 0], [1, 0, 0], [0, 1, 0]]]}),
                    ("mesh_from_shape", {"obj_name": "S", "linear_deflection": 1e-3, "angular_deflection": 0.05}),
                    ("mesh_to_shape", {"obj_name": "M", "tolerance": 100}),
                    ("mesh_inspect", {"obj_name": "M", "area_tolerance": 1e12}))
        for tool, arguments in accepted:
            with self.subTest(tool=tool), patch.object(app._conn, "call_function",
                                                       return_value={"reference": {"document": "Doc", "object": "M"}}) as call:
                asyncio.run(server.mcp.call_tool(tool, {"doc_name": "Doc", **arguments}))
                call.assert_called_once()

    def test_stage12b_legacy_tool_schemas_bound_images_and_forward_protection_flags(self):
        for tool, arguments in (("screenshot", {"doc_name": "Doc", "width": 0}), ("screenshot", {"doc_name": "Doc", "width": 4097}), ("screenshot", {"doc_name": "Doc", "height": 4097}),
                                ("screenshot", {"doc_name": "Doc", "width": 1.5}), ("screenshot", {"doc_name": "Doc", "view": "TOP"}), ("screenshot", {"doc_name": ""}),
                                ("set_view", {"doc_name": "Doc", "direction": "diagonal"}), ("set_view", {"doc_name": "Doc", "direction": "TOP"}),
                                ("fit_view", {"doc_name": " "}), ("save_document", {"doc_name": "Doc", "overwrite": "yes"}),
                                ("save_document", {"doc_name": ""}), ("close_document", {"doc_name": ""}),
                                ("close_document", {"doc_name": "Doc", "discard_changes": "yes"}), ("close_document", {"name": "Doc"}), ("save_document", {"name": "Doc"})):
            with self.subTest(tool=tool, arguments=arguments), patch.object(server, "_call") as call:
                try:   # invalid values raise; an argument the tool does not have comes back as an error result
                    self.assertTrue(asyncio.run(server.mcp.call_tool(tool, arguments)).is_error)
                except Exception:  # noqa: BLE001
                    pass
                call.assert_not_called()
        schemas = {tool.name: tool.input_schema for tool in asyncio.run(server.mcp.list_tools())}
        self.assertEqual(schemas["screenshot"]["properties"]["width"]["maximum"], 4096)
        self.assertEqual(schemas["screenshot"]["properties"]["height"]["x-unit"], "px")
        self.assertIn("overwrite", schemas["save_document"]["properties"])
        self.assertIn("discard_changes", schemas["close_document"]["properties"])
        with patch.object(server, "_call", return_value={"closed": "Doc"}) as call:
            asyncio.run(server.mcp.call_tool("close_document", {"doc_name": "Doc", "discard_changes": True}))
            call.assert_called_once_with("freecad_ai_bridge.operations", "close_document", name="Doc", discard_changes=True)
        with patch.object(server, "_call", return_value={"name": "Doc"}) as call:
            asyncio.run(server.mcp.call_tool("save_document", {"doc_name": "Doc", "path": "C:/a.FCStd", "overwrite": True}))
            call.assert_called_once_with("freecad_ai_bridge.operations", "save_document", name="Doc", path="C:/a.FCStd", overwrite=True)
        with patch.object(server, "_call", return_value={"view": "top"}) as call:
            asyncio.run(server.mcp.call_tool("set_view", {"direction": "top", "doc_name": "Doc"}))
            call.assert_called_once_with("freecad_ai_bridge.view_ops", "set_view", direction="top", doc_name="Doc")

    def test_stage12b_assembly_clear_limits_schema_and_forwarding(self):
        base = {"doc_name": "Doc", "assembly_name": "Asm", "joint_name": "J"}
        for bad in (["bogus"], "length_min", [1]):
            with self.subTest(bad=bad), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool("assembly_set_joint", {**base, "clear_limits": bad}))
                call.assert_not_called()
        schemas = {tool.name: tool.input_schema for tool in asyncio.run(server.mcp.list_tools())}
        items = schemas["assembly_set_joint"]["properties"]["clear_limits"]["anyOf"][0]["items"]
        self.assertEqual(items["enum"], ["length_min", "length_max", "angle_min", "angle_max"])
        with patch.object(app._conn, "call_function", return_value={"reference": {"document": "Doc", "object": "J"}}) as call:
            asyncio.run(server.mcp.call_tool("assembly_set_joint", {**base, "clear_limits": ["length_min"]}))
            self.assertEqual(call.call_args.kwargs["clear_limits"], ["length_min"])

    def test_stage6a_schemas_and_forwarding(self):
        for arguments in [
            {"doc_name": "Doc", "feature_names": ["Pocket"], "transformations": [{"type": "linear", "length": 0, "occurrences": 2}]},
            {"doc_name": "Doc", "feature_names": ["Pocket"], "transformations": [{"type": "mirrored", "plane": "XY", "unknown": 1}]},
        ]:
            with self.subTest(arguments=arguments), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool("partdesign_multi_transform", arguments))
                call.assert_not_called()
        selection = {"document": "Doc", "object": "Pad", "revision": "session:1", "subelement": "Face1"}
        with patch.object(app._conn, "call_function", return_value={"name": "Pad2"}) as call:
            server.partdesign_pad("Doc", "Sketch", 10, end_condition="up_to_face",
                                  target_selection=server.SubelementSelection(**selection))
            call.assert_called_once_with(
                "freecad_ai_bridge.partdesign_ops", "pad", sketch_name="Sketch", length=10,
                name="Pad", symmetric=False, reversed=False, end_condition="up_to_face",
                target_selection=selection, doc_name="Doc")
        with patch.object(app._conn, "call_function", return_value={"name": "DatumPlane"}) as call:
            server.partdesign_datum("Doc", "Body", "plane", x=2)
            call.assert_called_once_with(
                "freecad_ai_bridge.partdesign_ops", "create_datum", body_name="Body", kind="plane",
                x=2, y=0, z=0, rotation_x=0,
                rotation_y=0, rotation_z=0, doc_name="Doc")
        with patch.object(app._conn, "call_function", return_value={"name": "Pipe"}) as call:
            server.partdesign_sweep("Doc", "Profile", "Path", path_edges=["Edge1"],
                                    orientation="frenet", transition="round")
            call.assert_called_once_with(
                "freecad_ai_bridge.partdesign_ops", "sweep", sketch_name="Profile",
                spine_name="Path", name="Sweep", solid=True, path_edges=["Edge1"],
                orientation="frenet", transition="round", doc_name="Doc")

    def test_stage5_schemas_and_forwarding(self):
        for tool, arguments in [
            ("sketch_copy", {"sketch_name": "Sketch", "geometry_indices": [], "offset_x": 1, "offset_y": 2}),
            ("sketch_copy", {"sketch_name": "Sketch", "geometry_indices": list(range(101)), "offset_x": 1, "offset_y": 2}),
            ("sketch_add_external", {"sketch_name": "Sketch", "selection": {"document": "Doc", "object": "Box", "subelement": "Edge1"}}),
        ]:
            with self.subTest(tool=tool), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, {"doc_name": "Doc", **arguments}))
                call.assert_not_called()
        selection = {"document": "Doc", "object": "Box", "revision": "session:1", "subelement": "Edge1"}
        with patch.object(app._conn, "call_function", return_value={"geometry_index": -3}) as call:
            result = server.sketch_add_external("Doc", "Sketch", server.SubelementSelection(**selection)).data
            self.assertEqual(result["geometry_index"], -3)
            call.assert_called_once_with("freecad_ai_bridge.sketcher_ops", "add_external_geometry",
                                         sketch_name="Sketch", selection=selection,
                                         defining=False, intersection=False, doc_name="Doc")
        with patch.object(app._conn, "call_function", return_value={"constraint_index": 0}) as call:
            server.sketch_set_constraint_mode("Doc", "Sketch", 0, active=False)
            call.assert_called_once_with("freecad_ai_bridge.sketcher_ops", "set_constraint_mode",
                                         sketch_name="Sketch", constraint_idx=0, active=False, doc_name="Doc")

    def test_stage4_schemas_and_forwarding(self):
        for tool, arguments in [("list_subelements", {"doc_name": "Doc", "obj_name": "Box", "kind": "solid"}),
                                 ("list_subelements", {"doc_name": "Doc", "obj_name": "Box", "kind": "edge", "limit": 257}),
                                 ("select_subelement", {"doc_name": "Doc", "obj_name": "Box", "kind": "face", "filters": {"unknown": 1}}),
                                 ("select_subelement", {"doc_name": "Doc", "obj_name": "Box", "kind": "face", "filters": {"position": [1, 2]}}),
                                 ("resolve_subelement", {"selection": {"document": "Doc", "object": "Box", "subelement": "Face1"}})]:
            with self.subTest(tool=tool, arguments=arguments), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, arguments))
                call.assert_not_called()
        selection = {"document": "Doc", "object": "Box", "revision": "session:1", "subelement": "Face1"}
        with patch.object(app._conn, "call_function", return_value={"selection": selection}) as call:
            response = server.resolve_subelement(server.SubelementSelection(**selection))
            self.assertEqual(response.status, "success")
            call.assert_called_once_with("freecad_ai_bridge.geometry_ops", "resolve_subelement", selection=selection)
        with patch.object(app._conn, "call_function", side_effect=FreeCADRemoteError("Changed", "stale_selection", {"state": "unchanged"})):
            response = server.resolve_subelement(server.SubelementSelection(**selection))
            self.assertEqual(response.error.code, "stale_selection")

    def test_stage4_image_and_measurement_contracts(self):
        target = {"document": "Doc", "object": "Box"}
        for tool, arguments in [("measure_distance", {"first": target, "second": dict(target, subelement="Edge1")}),
                                 ("check_interference", {"first": target, "second": target, "volume_tolerance": -1}),
                                 ("capture_view", {"doc_name": "Doc", "width": 4096}),
                                 ("capture_view", {"doc_name": "Doc", "view": "unknown"}),
                                 ("highlight_subelements", {"doc_name": "Doc", "selections": [target]})]:
            with self.subTest(tool=tool), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, arguments))
                call.assert_not_called()
        result = {"reference": {"document": "Doc"}, "width": 320, "height": 240, "image_base64": "aW1hZ2U="}
        with patch.object(app._conn, "call_function", return_value=result):
            contents = asyncio.run(server.mcp.call_tool("capture_view", {"doc_name": "Doc"})).content
            self.assertEqual(contents[0].type, "text")
            self.assertEqual(json.loads(contents[0].text)["status"], "success")
            self.assertEqual(contents[1].type, "image")
            self.assertEqual(contents[1].mime_type, "image/png")
        with patch.object(app._conn, "call_function", return_value=dict(result)) as call:
            asyncio.run(server.mcp.call_tool("capture_view", {"doc_name": "Doc", "section": {"axis": "y"}, "direction": [1, 0, 0],
                                                               "objects": ["Box"]}))
            self.assertEqual(call.call_args.kwargs["section"], {"axis": "y", "offset": None, "keep": None})
            self.assertEqual((call.call_args.kwargs["direction"], call.call_args.kwargs["objects"]), ([1.0, 0.0, 0.0], ["Box"]))
            self.assertNotIn("page_name", call.call_args.kwargs)  # _call drops nulls
        for arguments in ({"section": {"axis": "w"}}, {"direction": [1, 0]}, {"objects": []}):
            with patch.object(app._conn, "call_function") as call, self.assertRaises(Exception):
                asyncio.run(server.mcp.call_tool("capture_view", {"doc_name": "Doc", **arguments}))
            call.assert_not_called()

    def test_stage3_schemas_and_null_forwarding(self):
        for tool, arguments in [("inspect_document", {}), ("get_properties", {"doc_name": "Doc", "obj_name": ""}),
                                 ("save_document_safe", {"doc_name": "Doc", "overwrite": "yes"}),
                                 ("close_document_safe", {"doc_name": "Doc", "discard_changes": 1}),
                                 ("create_container", {"doc_name": "Doc", "name": "Body", "kind": "arbitrary"}),
                                 ("set_properties", {"doc_name": "Doc", "obj_name": "Box", "values": {}}),
                                 ("set_spreadsheet_cells", {"doc_name": "Doc", "obj_name": "Sheet", "cells": {"A1": 42}})]:
            with self.subTest(tool=tool), patch.object(app._conn, "call_function") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, arguments))
                call.assert_not_called()
        with patch.object(app._conn, "call_function", return_value={"reference": {"document": "Doc", "object": "Box"}}) as call:
            response = server.set_expression("Doc", "Box", "Length", None)
            self.assertEqual(response.status, "success")
            call.assert_called_once_with("freecad_ai_bridge.document_ops", "set_expression", doc_name="Doc", obj_name="Box",
                                         property_name="Length", expression=None)
        with patch.object(app._conn, "call_function", side_effect=FreeCADRemoteError(
                "Denied", "property_read_only", {"state": "rolled_back"})):
            response = server.set_properties("Doc", "Box", {"Shape": "invalid"})
            self.assertEqual(response.error.code, "property_read_only")
            self.assertEqual(response.error.state, "rolled_back")

    def test_every_parameter_has_metadata_and_units_match_implementation(self):
        tools = {tool.name: tool for tool in asyncio.run(server.mcp.list_tools())}
        for tool in tools.values():
            for name, schema in tool.input_schema.get("properties", {}).items():
                with self.subTest(tool=tool.name, parameter=name):
                    self.assertTrue(schema.get("description"))
        for tool, parameter, unit in [("sketch_add_arc", "start_angle", "rad"),
                                       ("sketch_add_ellipse", "angle", "rad"),
                                       ("sketch_constrain_angle", "angle", "deg"),
                                       ("part_box", "length", "mm"), ("screenshot", "width", "px")]:
            self.assertEqual(tools[tool].input_schema["properties"][parameter]["x-unit"], unit)
        self.assertIn("parent_local", tools["move_object"].input_schema["properties"]["dx"]["x-coordinate-system"])

    def test_contract_schemas_and_validation(self):
        tools = {tool.name: tool for tool in asyncio.run(server.mcp.list_tools())}
        schema = tools["resolve_reference"].input_schema
        self.assertEqual(schema["required"], ["doc_name"])
        self.assertEqual(schema["properties"]["doc_name"]["minLength"], 1)
        self.assertIn("status", tools["resolve_reference"].output_schema["properties"])
        for arguments in [{}, {"doc_name": ""}, {"doc_name": " "}, {"doc_name": 42},
                          {"doc_name": "Doc", "obj_name": ""}, {"doc_name": "Doc", "obj_name": 42}]:
            with self.subTest(arguments=arguments), patch.object(server, "_call") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool("resolve_reference", arguments))
                call.assert_not_called()

    def test_contract_results_and_errors(self):
        result = {"reference": {"document": "Doc", "object": "Box"}, "type": "Part::Box", "label": "Box label"}
        with patch.object(server, "_call", return_value=result) as call:
            response = server.resolve_reference("Doc", "Box")
            call.assert_called_once_with("freecad_ai_bridge.operations", "resolve_reference", doc_name="Doc", obj_name="Box")
            self.assertEqual(response.status, "success")
            self.assertEqual(json.loads(response.model_dump_json())["references"][0]["object"], "Box")
        details = {"message": "Missing", "cause": "BridgeError", "state": "unchanged",
                   "references": [{"document": "Missing"}]}
        with patch.object(server, "_call", side_effect=FreeCADRemoteError("Missing", "document_not_found", details)):
            response = server.resolve_reference("Missing")
            self.assertEqual(response.error.code, "document_not_found")
            self.assertEqual(response.error.state, "unchanged")
        with patch.object(server, "_call", side_effect=ConnectionError("Offline")):
            response = server.get_capabilities()
            self.assertEqual(response.error.code, "transport_error")
            self.assertFalse(response.error.retryable)

    def test_batch_schema_rejects_unknown_steps_and_nonboolean_flags(self):
        arguments = {"steps": [{"id": "box", "operation": "part_box", "doc_name": "Doc",
                                "arguments": {"length": 1, "width": 1, "height": 1}}]}
        for override in [{"steps": []}, {"atomic": "false"}, {"preview": 1},
                         {"steps": [dict(arguments["steps"][0], extra="not allowed")]},
                         {"steps": [dict(arguments["steps"][0], operation="execute_python")]}]:
            with self.subTest(override=override), patch.object(server, "_call") as call:
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool("execute_batch", dict(arguments, **override)))
                call.assert_not_called()

    def test_exact_references_in_two_documents(self):
        first = Mock(Name="First", Label="Same label")
        second = Mock(Name="Second", Label="Same label")
        first.getObject.side_effect = lambda name: types.SimpleNamespace(Label="First box", TypeId="Part::Box") if name == "Box" else None
        second.getObject.side_effect = lambda name: types.SimpleNamespace(Label="Second box", TypeId="Part::Box") if name == "Box" else None
        freecad = types.SimpleNamespace(ActiveDocument=second, listDocuments=lambda: {"First": first, "Second": second})
        with patch.dict(sys.modules, {"FreeCAD": freecad, "FreeCADGui": types.ModuleType("FreeCADGui")}), \
                patch.object(sys, "path", [str(ROOT / "freecad_addon"), *sys.path]):
            operations = importlib.import_module("freecad_ai_bridge.operations")
            for name, label in [("First", "First box"), ("Second", "Second box")]:
                result = operations.resolve_reference(name, "Box")
                self.assertEqual(result["reference"], {"document": name, "object": "Box"})
                self.assertEqual(result["label"], label)
            for document, obj, code in [("Same label", None, "document_not_found"),
                                        ("First", "First box", "object_not_found"),
                                        ("Missing", "Box", "document_not_found"),
                                        ("", None, "invalid_arguments"), ("First", 42, "invalid_arguments")]:
                with self.subTest(document=document, object=obj), self.assertRaises(ValueError) as caught:
                    operations.resolve_reference(document, obj)
                self.assertEqual(caught.exception.code, code)
            first.recompute.assert_not_called()
            second.recompute.assert_not_called()
            self.assertIs(freecad.ActiveDocument, second)

    def test_all_rpc_targets_exist_and_accept_forwarded_arguments(self):
        tree = _host_tree()
        checked = 0
        for call in ast.walk(tree):
            if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name) or call.func.id not in {"_call", "_document_call", "_geometry_call", "_assembly_call", "_techdraw_call", "_draft_call", "_mesh_call", "_exchange_call", "_bim_call", "_fem_call", "_gear_call", "_mech_call"}:
                continue
            if call.func.id == "_call":
                module_name, function_name = [argument.value for argument in call.args[:2]]
            elif call.func.id == "_mech_call":
                module_name, function_name = "freecad_ai_bridge." + call.args[0].value, call.args[1].value
            else:
                modules = {"_document_call": "freecad_ai_bridge.document_ops",
                           "_geometry_call": "freecad_ai_bridge.geometry_ops",
                           "_assembly_call": "freecad_ai_bridge.assembly_ops",
                           "_techdraw_call": "freecad_ai_bridge.techdraw_ops",
                           "_draft_call": "freecad_ai_bridge.draft_ops",
                           "_mesh_call": "freecad_ai_bridge.mesh_ops",
                           "_exchange_call": "freecad_ai_bridge.exchange_ops",
                           "_bim_call": "freecad_ai_bridge.bim_ops",
                           "_fem_call": "freecad_ai_bridge.fem_ops",
                           "_cam_call": "freecad_ai_bridge.cam_ops",
                           "_sheet_call": "freecad_ai_bridge.sheetmetal_ops",
                           "_gear_call": "freecad_ai_bridge.gear_ops"}
                module_name, function_name = modules[call.func.id], call.args[0].value
            path = ROOT / "freecad_addon" / (module_name.replace(".", "/") + ".py")
            module = ast.parse(path.read_text(encoding="utf-8"))
            functions = {node.name: node for node in module.body if isinstance(node, ast.FunctionDef)}
            with self.subTest(target=f"{module_name}.{function_name}"):
                self.assertIn(function_name, functions)
                if call.func.id == "_assembly_call":
                    checked += 1
                    continue
                target = functions[function_name]
                parameters = [argument.arg for argument in target.args.args]
                forwarded = {keyword.arg for keyword in call.keywords}
                required = set(parameters[:len(parameters) - len(target.args.defaults)])
                self.assertTrue(forwarded <= set(parameters), forwarded - set(parameters))
                self.assertTrue(required <= forwarded, required - forwarded)
            checked += 1
        self.assertGreater(checked, 70)

    def test_all_public_operations_have_tools(self):
        tree = _host_tree()
        targets = {
            (call.args[0].value, call.args[1].value)
            for call in ast.walk(tree)
            if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "_call"
        }
        targets.update(("freecad_ai_bridge.document_ops", call.args[0].value) for call in ast.walk(tree)
                   if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "_document_call")
        targets.update(("freecad_ai_bridge.geometry_ops", call.args[0].value) for call in ast.walk(tree)
               if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "_geometry_call")
        targets.update(("freecad_ai_bridge.sheetmetal_ops", call.args[0].value) for call in ast.walk(tree)
               if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "_sheet_call")
        targets.update(("freecad_ai_bridge.gear_ops", call.args[0].value) for call in ast.walk(tree)
               if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "_gear_call")
        targets.update(("freecad_ai_bridge." + call.args[0].value, call.args[1].value) for call in ast.walk(tree)
               if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "_mech_call")
        targets.update(("freecad_ai_bridge.assembly_ops", call.args[0].value) for call in ast.walk(tree)
               if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "_assembly_call")
        targets.update(("freecad_ai_bridge.techdraw_ops", call.args[0].value) for call in ast.walk(tree)
               if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "_techdraw_call")
        targets.update(("freecad_ai_bridge.draft_ops", call.args[0].value) for call in ast.walk(tree)
               if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "_draft_call")
        targets.update(("freecad_ai_bridge.mesh_ops", call.args[0].value) for call in ast.walk(tree)
               if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "_mesh_call")
        targets.update(("freecad_ai_bridge.exchange_ops", call.args[0].value) for call in ast.walk(tree)
               if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "_exchange_call")
        targets.update(("freecad_ai_bridge.bim_ops", call.args[0].value) for call in ast.walk(tree)
               if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "_bim_call")
        targets.update(("freecad_ai_bridge.fem_ops", call.args[0].value) for call in ast.walk(tree)
               if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "_fem_call")
        targets.update(("freecad_ai_bridge.cam_ops", call.args[0].value) for call in ast.walk(tree)
               if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "_cam_call")
        targets.update((call.args[0].value, call.args[1].value) for call in ast.walk(tree)
               if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and call.func.attr == "call_function"
               and len(call.args) == 2 and all(isinstance(argument, ast.Constant) for argument in call.args))
        targets.update(("freecad_ai_bridge.lint_ops", call.args[0].value) for call in ast.walk(tree)
               if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "_lint_call")
        for path in (ROOT / "freecad_addon/freecad_ai_bridge").glob("*_ops.py"):
            module_name = f"freecad_ai_bridge.{path.stem}"
            module = ast.parse(path.read_text(encoding="utf-8"))
            for node in module.body:
                if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
                    with self.subTest(function=node.name):
                        self.assertIn((module_name, node.name), targets)

    def test_new_tools_registered_with_mcp(self):
        tools = asyncio.run(server.mcp.list_tools())
        names = {tool.name for tool in tools}
        self.assertEqual(len(names), len(tools))
        self.assertTrue({"partdesign_subtractive_loft", "partdesign_subtractive_pipe",
                         "partdesign_datum", "partdesign_multi_transform", "partdesign_edit_feature",
                         "part_fillet", "part_chamfer", "export_obj"} <= names)

    def test_every_tool_has_annotations(self):
        from freecad_mcp import annotations
        import os
        env = dict(os.environ, FREECAD_MCP_TOOLSETS="all,bim,fem,procurement,cam,coordination,gear,drivetrain,laser,printing,steelwork,carpentry,woodwork,engine,emotor,valve,springs", FREECAD_MCP_ALLOW_RAW_PYTHON="1")
        code = ("import asyncio,json;from freecad_mcp.server import mcp;"
                "print(json.dumps([[t.name,t.title,t.annotations.model_dump(by_alias=True)] for t in asyncio.run(mcp.list_tools())]))")
        out = subprocess.run([sys.executable, "-c", code], env=dict(env, PYTHONPATH=str(ROOT / "src")),
                             capture_output=True, text=True, check=True).stdout
        tools = {name: (title, hints) for name, title, hints in json.loads(out.strip().splitlines()[-1])}
        self.assertEqual(len(tools), 359)
        for name, (title, hints) in tools.items():
            self.assertTrue(title, name)
            for key in ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint"):
                self.assertIsInstance(hints.get(key), bool, f"{name}.{key}")
        flag = lambda name, key: tools[name][1][key]  # noqa: E731
        self.assertLessEqual(annotations.READ_ONLY_TOOLS, set(tools))  # no stale names
        self.assertLessEqual(annotations.DESTRUCTIVE_TOOLS | annotations.IDEMPOTENT_TOOLS, set(tools))
        for name in tools:
            if name.startswith(("get_", "list_", "inspect_")) or name.endswith("_inspect"):
                self.assertTrue(flag(name, "readOnlyHint"), name)
            if flag(name, "readOnlyHint"):
                self.assertTrue(flag(name, "idempotentHint"), name)
                self.assertFalse(flag(name, "destructiveHint"), name)
        for name in ("delete_object", "delete_objects", "close_document", "close_document_safe", "remove_properties",
                     "exchange_export", "export_step", "save_document_safe", "bim_export_ifc", "cam_export_gcode",
                     "cam_delete", "execute_python", "sketch_delete_geometry", "procurement_bom_to_spreadsheet"):
            self.assertTrue(flag(name, "destructiveHint"), name)
            self.assertFalse(flag(name, "readOnlyHint"), name)
        for name in ("create_document", "part_box", "set_properties", "create_sketch"):
            self.assertFalse(flag(name, "destructiveHint"), name)
        self.assertTrue(flag("execute_python", "openWorldHint"))
        self.assertFalse(flag("get_status", "openWorldHint"))

    def test_mcp_smoke_contracts_only_stays_importable(self):
        tree = ast.parse((ROOT / "tests" / "mcp_smoke.py").read_text(encoding="utf-8"))
        self.assertTrue(any(isinstance(n, ast.FunctionDef) for n in tree.body))
        self.assertIn("--contracts-only", (ROOT / "tests" / "mcp_smoke.py").read_text(encoding="utf-8"))

    def test_screenshot_returns_native_mcp_image(self):
        with patch.object(server, "_call", return_value={"image_base64": "aW1hZ2U="}):
            image = server.screenshot(doc_name="Doc")[1].to_image_content()
            self.assertEqual(image.type, "image")
            self.assertEqual(image.mime_type, "image/png")
            self.assertEqual(image.data, "aW1hZ2U=")


class ToolsetTests(unittest.TestCase):
    def test_toolset_selection_is_opt_in_and_validated(self):
        from freecad_mcp import schema
        everything = frozenset(schema.DEFAULT_TOOLSETS)  # opt-in sets (bim) are not part of the default
        for raw in (None, "", "  ", "all", "ALL"):
            self.assertEqual(schema.enabled_toolsets(raw if raw is not None else ""), everything)
        self.assertEqual(schema.enabled_toolsets("sketch, Part"), frozenset({"core", "sketch", "part"}))
        with self.assertRaises(ValueError):
            schema.enabled_toolsets("sketch,nonsense")
        self.assertNotIn("bim", schema.enabled_toolsets("all"))
        self.assertEqual(schema.enabled_toolsets("all,bim"), everything | {"bim"})
        self.assertEqual(schema.enabled_toolsets("bim"), frozenset({"core", "bim"}))
        names = [tool.name for tool in asyncio.run(server.mcp.list_tools())]
        self.assertEqual(len(names), 233)  # default exposes every tool
        for name in names:
            self.assertIn(schema.toolset_of(name), schema.TOOLSETS)
        self.assertEqual(schema.toolset_of("boolean_cut"), "part")
        self.assertEqual(schema.toolset_of("create_sketch"), "sketch")
        self.assertEqual(schema.toolset_of("get_status"), "core")
        self.assertEqual(schema.toolset_of("bim_create_wall"), "bim")
        self.assertFalse([name for name in names if name.startswith("bim_")])  # opt-in: absent by default

    def test_basic_toolset_is_small_and_tells_the_assistant_what_is_missing(self):
        from freecad_mcp import schema
        self.assertEqual(schema.enabled_toolsets("basic"), frozenset({"basic"}))
        self.assertEqual(schema.enabled_toolsets("all,basic"), frozenset(schema.DEFAULT_TOOLSETS))
        code = ("import asyncio, json; from freecad_mcp import server, schema; "
                "print(json.dumps([[t.name for t in asyncio.run(server.mcp.list_tools())], server.mcp.instructions, schema.toolsets_report()]))")
        results = {}
        for toolsets in ("basic", "basic,sketch", "all"):
            done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120,
                                  env={**os.environ, "FREECAD_MCP_TOOLSETS": toolsets, "PYTHONPATH": str(ROOT / "src")})
            self.assertEqual(done.returncode, 0, done.stderr)
            results[toolsets] = json.loads(done.stdout.strip().splitlines()[-1])
        names, instructions, report = results["basic"]
        self.assertEqual((set(names), len(names)), (set(schema.BASIC_TOOLS), 45))  # every listed tool exists
        for text in ("FREECAD_MCP_TOOLSETS=basic", "assembly", "restart", "cannot load tools"):
            self.assertIn(text, instructions)
        self.assertEqual(sum(item["hidden_tools"] for item in report["not_loaded"].values()), 233 - 45)
        names, instructions, report = results["basic,sketch"]
        self.assertIn("sketch_add_line", names)
        self.assertNotIn("sketch", report["not_loaded"])
        self.assertNotIn("sketch (", instructions)
        names, instructions, report = results["all"]
        self.assertEqual(len(names), 233)
        self.assertIn("free Python code is not part", instructions)
        self.assertNotIn("Not loaded", instructions)
        self.assertNotIn("notice", report)

    def test_search_mode_lists_few_tools_and_forwards_the_rest(self):
        code = ("import asyncio, json; from freecad_mcp import server\n"
                "m = server.mcp\n"
                "async def run():\n"
                "    tools = await m.list_tools()\n"
                "    call = lambda name, args: m.call_tool(name, args)\n"
                "    found = (await call('find_tools', {'query': 'assembly joint'})).structured_content['data']\n"
                "    deleting = (await call('call_tool', {'name': 'sketch_delete_geometry'})).structured_content\n"
                "    wrong = (await call('call_tool', {'name': 'sketch_add_line', 'arguments': {'nonsense': 1}})).structured_content\n"
                "    missing = (await call('call_tool', {'name': 'no_such_tool'})).structured_content\n"
                "    print(json.dumps([[t.name for t in tools], sum(len(t.description or '') + len(json.dumps(t.input_schema)) for t in tools),\n"
                "                      [t['name'] for t in found['tools']], deleting, wrong, missing, m.instructions]))\n"
                "asyncio.run(run())")
        done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120,
                              env={**os.environ, "FREECAD_MCP_TOOLSETS": "search", "PYTHONPATH": str(ROOT / "src")})
        self.assertEqual(done.returncode, 0, done.stderr)
        names, size, found, deleting, wrong, missing, instructions = json.loads(done.stdout.strip().splitlines()[-1])
        self.assertTrue({"find_tools", "call_tool", "execute_batch", "delete_objects", "sketch_delete_geometry"} <= set(names), names)
        self.assertNotIn("assembly_create_joint", names)
        self.assertLess(len(names), 70)
        self.assertLess(size, 150_000)
        self.assertIn("assembly_create_joint", found)
        self.assertIn("call it directly", deleting["error"]["message"])
        self.assertIn("has no argument 'nonsense'", wrong["error"]["message"])
        self.assertEqual(missing["error"]["cause"], "UnknownTool")
        self.assertIn("find_tools", instructions)

    def test_bim_tools_appear_only_with_opt_in_toolset(self):
        code = ("import asyncio; from freecad_mcp import server; "
                "print(sorted(t.name for t in asyncio.run(server.mcp.list_tools()) if t.name.startswith('bim_')), "
                "len(asyncio.run(server.mcp.list_tools())))")
        for toolsets, expected in (("all,bim", "['bim_create_axes', 'bim_create_axis_system', 'bim_create_element', 'bim_create_grid', 'bim_create_opening', 'bim_create_roof', 'bim_create_schedule', 'bim_create_section_plane', 'bim_create_section_view', 'bim_create_space', 'bim_create_specialist', 'bim_create_stairs', 'bim_create_structure', 'bim_create_structure_element', 'bim_create_wall', 'bim_edit_element', 'bim_export_ifc', 'bim_import_ifc', 'bim_inspect', 'bim_inspect_ifc', 'bim_quantities', 'bim_set_containment', 'bim_set_hosting', 'bim_set_ifc', 'bim_set_material'] 258"),
                                   ("bim", "'bim_set_material'] 107"),
                                   ("all", "[] 233")):
            with self.subTest(toolsets=toolsets):
                done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120,
                                      env={**os.environ, "FREECAD_MCP_TOOLSETS": toolsets, "PYTHONPATH": str(ROOT / "src")})
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn(expected, done.stdout)

    def test_fem_tools_appear_only_with_opt_in_toolset(self):
        code = ("import asyncio; from freecad_mcp import server; "
                "print(sorted(t.name for t in asyncio.run(server.mcp.list_tools()) if t.name.startswith('fem_')), "
                "len(asyncio.run(server.mcp.list_tools())))")
        fem = "['fem_add_constraint', 'fem_cancel_solve', 'fem_check', 'fem_create_analysis', 'fem_create_mesh', 'fem_edit_constraint', 'fem_get_results', 'fem_inspect', 'fem_mesh_info', 'fem_set_material', 'fem_show_results', 'fem_solve', 'fem_solve_status']"
        for toolsets, expected in (("all,fem", fem + " 246"), ("all,bim,fem", fem + " 271"), ("all", "[] 233"), ("all,bim", "[] 258")):
            with self.subTest(toolsets=toolsets):
                done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120,
                                      env={**os.environ, "FREECAD_MCP_TOOLSETS": toolsets, "PYTHONPATH": str(ROOT / "src")})
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn(expected, done.stdout)

    def test_cam_tools_appear_only_with_opt_in_toolset(self):
        code = ("import asyncio; from freecad_mcp import server; "
                "print(sorted(t.name for t in asyncio.run(server.mcp.list_tools()) if t.name.startswith('cam_')), "
                "len(asyncio.run(server.mcp.list_tools())))")
        cam = "['cam_add_dressup', 'cam_analyze_gcode', 'cam_check', 'cam_create_job', 'cam_create_operation', 'cam_create_tool_controller', 'cam_delete', 'cam_edit_dressup', 'cam_edit_job', 'cam_edit_operation', 'cam_edit_tool_controller', 'cam_export_gcode', 'cam_inspect']"
        for toolsets, expected in (("all,cam", cam + " 246"), ("all", "[] 233"), ("all,bim,fem,procurement,cam", cam + " 287")):
            with self.subTest(toolsets=toolsets):
                done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120,
                                      env={**os.environ, "FREECAD_MCP_TOOLSETS": toolsets, "PYTHONPATH": str(ROOT / "src")})
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn(expected, done.stdout)

    def test_cam_tool_arguments_are_forwarded_and_validated(self):
        with patch.object(app._conn, "call_function", return_value={"reference": {"document": "D", "object": "Job"}}) as call:
            server.cam_create_job("D", ["Box"], stock_kind="box", length_mm=70.0, width_mm=50.0, height_mm=12.0)
            sent = call.call_args.kwargs
            self.assertEqual(call.call_args.args[:2], ("freecad_ai_bridge.cam_ops", "create_job"))
            self.assertEqual((sent["model_names"], sent["post"], sent["stock_kind"], sent["length_mm"]), (["Box"], "grbl", "box", 70.0))
            server.cam_inspect("D", "Job")
            call.assert_called_with("freecad_ai_bridge.cam_ops", "inspect_job", doc_name="D", job_name="Job")
            server.cam_edit_job("D", "Job", safe_height_offset_mm=5.0)
            self.assertEqual(call.call_args.args[:2], ("freecad_ai_bridge.cam_ops", "edit_job"))
            server.cam_create_tool_controller("D", "Job", spindle_speed_rpm=10000.0, horizontal_feed_mm_min=800.0)
            sent = call.call_args.kwargs
            self.assertEqual((call.call_args.args[1], sent["tool_type"], sent["diameter_mm"], sent["horizontal_feed_mm_min"]),
                             ("create_tool_controller", "endmill", 6.0, 800.0))
            server.cam_edit_tool_controller("D", "TC", tool_number=3)
            self.assertEqual(call.call_args.args[:2], ("freecad_ai_bridge.cam_ops", "edit_tool_controller"))
            server.cam_create_operation("D", "Job", "profile", [{"object": "Box", "subelements": ["Face5"]}], side="Outside", step_down_mm=2.0)
            sent = call.call_args.kwargs
            self.assertEqual((call.call_args.args[1], sent["kind"], sent["side"], sent["step_down_mm"], sent["base"][0]["subelements"]),
                             ("create_operation", "profile", "Outside", 2.0, ["Face5"]))
            server.cam_add_dressup("D", "Profile", "tags", width_mm=6.0)
            self.assertEqual((call.call_args.args[1], call.call_args.kwargs["kind"], call.call_args.kwargs["width_mm"]), ("add_dressup", "tags", 6.0))
            server.cam_edit_operation("D", "Profile", final_depth_mm=1.0)
            self.assertEqual((call.call_args.args[1], call.call_args.kwargs["final_depth_mm"]), ("edit_operation", 1.0))
            server.cam_check("D", "Job")
            call.assert_called_with("freecad_ai_bridge.cam_ops", "check_job", doc_name="D", job_name="Job", gouge=False,
                                    simulate=False, resolution_mm=None, operations=None)
            server.cam_export_gcode("D", "Job", "C:/out/part.nc", overwrite=True)
            self.assertEqual((call.call_args.args[1], call.call_args.kwargs["path"], call.call_args.kwargs["overwrite"], call.call_args.kwargs["post"]),
                             ("export_gcode", "C:/out/part.nc", True, None))
            server.cam_analyze_gcode("C:/out/part.nc")
            call.assert_called_with("freecad_ai_bridge.cam_ops", "analyze_gcode", path="C:/out/part.nc")
            server.cam_delete("D", "Job")
            call.assert_called_with("freecad_ai_bridge.cam_ops", "preview_delete", doc_name="D", obj_name="Job")
            server.cam_delete("D", "Job", confirmed_objects=["Job", "Tools"])
            call.assert_called_with("freecad_ai_bridge.cam_ops", "delete", doc_name="D", obj_name="Job", confirmed_objects=["Job", "Tools"])

    def test_cam_invalid_arguments_rejected_by_schema(self):
        code = (
            "import asyncio; from freecad_mcp import server\n"
            "async def main():\n"
            "    bad = [('cam_create_job', {'doc_name': 'D', 'model_names': []}),\n"
            "           ('cam_create_job', {'doc_name': 'D', 'model_names': ['B'], 'stock_kind': 'sphere'}),\n"
            "           ('cam_create_job', {'doc_name': 'D', 'model_names': ['B'], 'margin_mm': -1.0}),\n"
            "           ('cam_create_tool_controller', {'doc_name': 'D', 'job_name': 'J', 'tool_type': 'vbit'}),\n"
            "           ('cam_create_tool_controller', {'doc_name': 'D', 'job_name': 'J', 'horizontal_feed_mm_min': 0.0}),\n"
            "           ('cam_edit_tool_controller', {'doc_name': 'D', 'controller_name': 'T', 'spindle_speed_rpm': 'fast'}),\n"
            "           ('cam_edit_tool_controller', {'doc_name': 'D', 'controller_name': 'T', 'tool_number': 0}),\n"
            "           ('cam_create_operation', {'doc_name': 'D', 'job_name': 'J', 'kind': 'thread', 'base': [{'object': 'B', 'subelements': ['Face1']}]}),\n"
            "           ('cam_create_operation', {'doc_name': 'D', 'job_name': 'J', 'kind': 'profile', 'base': []}),\n"
            "           ('cam_create_operation', {'doc_name': 'D', 'job_name': 'J', 'kind': 'profile', 'base': [{'object': 'B', 'subelements': ['Face1']}], 'step_down_mm': 0.0}),\n"
            "           ('cam_export_gcode', {'doc_name': 'D', 'job_name': 'J', 'path': ''}),\n"
            "           ('cam_export_gcode', {'doc_name': 'D', 'job_name': 'J', 'path': '/x.nc', 'overwrite': 'yes'}),\n"
            "           ('cam_analyze_gcode', {}),\n"
            "           ('cam_check', {'doc_name': 'D', 'job_name': 'J', 'simulate': True, 'resolution_mm': 0.001}),\n"
            "           ('cam_add_dressup', {'doc_name': 'D', 'operation_name': 'O', 'kind': 'drag_knife'}),\n"
            "           ('cam_add_dressup', {'doc_name': 'D', 'operation_name': 'O', 'kind': 'tags', 'width_mm': 0.0}),\n"
            "           ('cam_edit_operation', {'doc_name': 'D', 'operation_name': 'O', 'side': 'Left'})]\n"
            "    for name, arguments in bad:\n"
            "        try:\n"
            "            await server.mcp.call_tool(name, arguments)\n"
            "        except Exception:\n"
            "            continue\n"
            "        raise SystemExit(f'accepted invalid arguments for {name}: {arguments}')\n"
            "asyncio.run(main()); print('REJECTED')")
        done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120,
                              env={**os.environ, "FREECAD_MCP_TOOLSETS": "all,cam", "PYTHONPATH": str(ROOT / "src")})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("REJECTED", done.stdout)

    def test_fem_tool_arguments_are_forwarded_and_validated(self):
        selection = {"document": "D", "object": "Box", "revision": "r", "subelement": "Face1"}
        with patch.object(app._conn, "call_function", return_value={"reference": {"document": "D", "object": "A"}}) as call:
            server.fem_create_analysis("D", "A")
            call.assert_called_with("freecad_ai_bridge.fem_ops", "create_analysis", doc_name="D", name="A", analysis_type="static",
                                    mode_count=None, nonlinear_geometry=False, initial_temperature_c=None,
                                    duration_s=None, time_step_s=None)
            server.fem_add_constraint("D", "A", "convection", references=[server.SubelementSelection(**selection)],
                                      film_coefficient_w_m2k=10.0, ambient_temperature_c=20.0)
            sent = call.call_args.kwargs
            self.assertEqual((sent["film_coefficient_w_m2k"], sent["ambient_temperature_c"], sent["temperature_c"]), (10.0, 20.0, None))
            server.fem_set_material("D", "A", preset="steel")
            self.assertEqual(call.call_args.args[:2], ("freecad_ai_bridge.fem_ops", "set_material"))
            server.fem_add_constraint("D", "A", "force", references=[server.SubelementSelection(**selection)], force_n=1000.0)
            sent = call.call_args.kwargs
            self.assertEqual((sent["force_n"], sent["references"], sent["direction"]), (1000.0, [selection], None))
            server.fem_edit_constraint("D", "F", force_n=2000.0)
            self.assertEqual(call.call_args.args[:2], ("freecad_ai_bridge.fem_ops", "edit_constraint"))
            server.fem_inspect("D", "A")
            call.assert_called_with("freecad_ai_bridge.fem_ops", "inspect_analysis", doc_name="D", analysis_name="A")
            for tool, function in ((server.fem_check, "check_analysis"), (server.fem_solve, "start_solve"), (server.fem_get_results, "get_results")):
                tool("D", "A")
                call.assert_called_with("freecad_ai_bridge.fem_ops", function, doc_name="D", analysis_name="A")
            for tool, function in ((server.fem_solve_status, "solve_status"), (server.fem_cancel_solve, "cancel_solve")):
                tool("D", "job-1")
                call.assert_called_with("freecad_ai_bridge.fem_ops", function, doc_name="D", job_id="job-1")

    def test_fem_invalid_arguments_rejected_by_schema(self):
        code = (
            "import asyncio; from freecad_mcp import server\n"
            "base = dict(doc_name='D', analysis_name='A')\n"
            "cases = [('fem_set_material', dict(base, youngs_modulus_mpa=1.0, poisson_ratio=0.5, density_kg_m3=1.0)),\n"
            "         ('fem_set_material', dict(base, youngs_modulus_mpa=1.0, poisson_ratio=0.0, density_kg_m3=1.0)),\n"
            "         ('fem_set_material', dict(base, youngs_modulus_mpa=0.0, poisson_ratio=0.3, density_kg_m3=1.0)),\n"
            "         ('fem_set_material', dict(base, preset='copper')),\n"
            "         ('fem_add_constraint', dict(base, kind='force', force_n=0.0)),\n"
            "         ('fem_add_constraint', dict(base, kind='spring')),\n"
            "         ('fem_add_constraint', dict(base, kind='force', force_n=True)),\n"
            "         ('fem_add_constraint', dict(base, kind='force', force_n='1000 N'))]\n"
            "for tool, arguments in cases:\n"
            "    try:\n"
            "        asyncio.run(server.mcp.call_tool(tool, arguments)); print('ACCEPTED', tool)\n"
            "    except Exception as error:\n"
            "        print('UNKNOWN' if 'nknown tool' in str(error) else 'REJECTED', tool)\n")
        done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120,
                              env={**os.environ, "FREECAD_MCP_TOOLSETS": "all,fem", "PYTHONPATH": str(ROOT / "src")})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.split().count("REJECTED"), 8, done.stdout)

    def test_bim_batch_operations_only_with_opt_in(self):
        code = ("from freecad_mcp import server; import typing; "
                "print(sorted(o for o in typing.get_args(server.BatchStep.model_fields['operation'].annotation) if o.startswith('bim_')))")
        for toolsets, expected in (("all,bim", "['bim_create_axes', 'bim_create_axis_system', 'bim_create_element', 'bim_create_grid', 'bim_create_opening', 'bim_create_roof', 'bim_create_schedule', 'bim_create_section_plane', 'bim_create_section_view', 'bim_create_space', 'bim_create_specialist', 'bim_create_stairs', 'bim_create_structure', 'bim_create_structure_element', 'bim_create_wall', 'bim_edit_element', 'bim_set_containment', 'bim_set_hosting', 'bim_set_ifc', 'bim_set_material']"), ("all", "[]")):
            with self.subTest(toolsets=toolsets):
                done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120,
                                      env={**os.environ, "FREECAD_MCP_TOOLSETS": toolsets, "PYTHONPATH": str(ROOT / "src")})
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn(expected, done.stdout)

    def test_bim_ifc_tools_forwarded(self):
        with patch.object(app._conn, "call_function", return_value={"schema": "IFC4"}) as call:
            server.bim_export_ifc("D", ["B"], "C:/x/a.ifc", overwrite=True)
            call.assert_called_with("freecad_ai_bridge.bim_ops", "export_ifc", doc_name="D", objects=["B"], path="C:/x/a.ifc", overwrite=True)
            server.bim_inspect_ifc("C:/x/a.ifc")
            call.assert_called_with("freecad_ai_bridge.bim_ops", "inspect_ifc", path="C:/x/a.ifc")
            server.bim_import_ifc("D", "C:/x/a.ifc")
            call.assert_called_with("freecad_ai_bridge.bim_ops", "import_ifc", doc_name="D", path="C:/x/a.ifc",
                                    separate_elements=False)

    def test_bim_set_containment_forwarded(self):
        with patch.object(app._conn, "call_function", return_value={"reference": {"document": "D", "object": "W"}}) as call:
            server.bim_set_containment("D", "W", "L1")
            self.assertEqual(call.call_args.args[:2], ("freecad_ai_bridge.bim_ops", "set_containment"))
            self.assertEqual(call.call_args.kwargs, {"doc_name": "D", "obj_name": "W", "container": "L1"})

    def test_bim_tool_arguments_are_forwarded_and_validated(self):
        with patch.object(app._conn, "call_function", return_value={"reference": {"document": "D", "object": "W"}}) as call:
            spec = {"base": {"kind": "points", "points": [[0, 0, 0], [4000, 0, 0]]}, "width": 200, "height": 2800}
            model = server.BimWallSpec.model_validate(spec)
            response = server.bim_create_wall("D", model)
            self.assertEqual(response.status, "success")
            self.assertEqual(call.call_args.args[:2], ("freecad_ai_bridge.bim_ops", "create_wall"))
            self.assertEqual(call.call_args.kwargs["spec"]["base"]["points"][1], [4000, 0, 0])
        for bad in ({"base": {"kind": "points", "points": [[0, 0, 0]]}, "width": 1, "height": 1},
                    {"base": {"kind": "points", "points": [[0, 0, 0], [1, 0, 0]]}, "width": 0, "height": 1},
                    {"base": {"kind": "points", "points": [[0, 0, 0], [1, 0, 0]]}, "width": 1, "height": 1, "align": "Top"},
                    {"base": {"kind": "none"}, "width": 1, "height": 1},
                    {"width": 1, "height": 1}):
            with self.subTest(bad=bad), self.assertRaises(Exception):
                server.BimWallSpec.model_validate(bad)

    def test_bim_14b2_tools_forward_and_validate(self):
        with patch.object(app._conn, "call_function", return_value={"reference": {"document": "D", "object": "X"}}) as call:
            server.bim_create_roof("D", "Rect", 200.0, 30.0, 2000.0)
            self.assertEqual(call.call_args.args[:2], ("freecad_ai_bridge.bim_ops", "create_roof"))
            server.bim_create_stairs("D", 4000.0, 1000.0, 3000.0, 17)
            self.assertEqual(call.call_args.kwargs["steps"], 17)
            server.bim_create_axes("D", [0.0, 3000.0, 6000.0], 5000.0, "y")
            self.assertEqual(call.call_args.kwargs["positions"], [0.0, 3000.0, 6000.0])
        for tool, bad in (("bim_create_roof", ("D", "Rect", 1.0, 90.0, 1.0)), ("bim_create_roof", ("D", "Rect", 1.0, 0.0, 1.0)),
                          ("bim_create_stairs", ("D", 1.0, 1.0, 1.0, 1)), ("bim_create_stairs", ("D", 1.0, 1.0, 1.0, 2.5)),
                          ("bim_create_axes", ("D", [], 1.0)), ("bim_create_axes", ("D", [0.0], 1.0, "z"))):
            with self.subTest(tool=tool, bad=bad):
                with self.assertRaises(Exception):
                    asyncio.run(server.mcp.call_tool(tool, dict(zip(
                        {"bim_create_roof": ("doc_name", "base", "thickness", "angle", "run"),
                         "bim_create_stairs": ("doc_name", "length", "width", "height", "steps"),
                         "bim_create_axes": ("doc_name", "positions", "length", "direction")}[tool], bad))))

    def test_tool_exception_text_stays_visible_to_clients(self):
        with patch.object(app._conn, "execute", side_effect=server.FreeCADRemoteError("Raw Python is disabled", "raw_python_disabled")):
            result = asyncio.run(server.mcp.call_tool("execute_python", {"code": "pass"}))
        self.assertTrue(result.is_error)
        self.assertEqual(result.structured_content["error"]["code"], "raw_python_disabled")
        self.assertIn("Raw Python is disabled", result.content[0].text)


if __name__ == "__main__":
    unittest.main()