"""Tool search of search mode: German wording and words from other CAD programs find the tool."""
import asyncio
import os
import subprocess
import sys
import unittest
from pathlib import Path

QUERIES = {
    "Skizze extrudieren": ("partdesign_pad", "part_extrude"),
    "Lochkreis": ("partdesign_hole_pattern", "partdesign_polar_pattern"),
    "Kanten abrunden": ("partdesign_fillet", "part_fillet", "sketch_fillet"),
    "Stückliste erstellen": ("assembly_create_bom", "techdraw_create_bom_table"),
    "Körper spiegeln": ("partdesign_mirrored", "mirror_object"),
    "Schnittansicht in der Zeichnung": ("techdraw_create_section",),
    "Blech abwickeln": ("sheetmetal_unfold",),
    "extrude cut": ("partdesign_pocket",),
    "mate two parts": ("assembly_create_joint",),
    "bill of materials": ("assembly_create_bom", "assembly_get_bom"),
    "convert stl to solid": ("mesh_to_shape",),
}
PROBE = """
import json, sys
from freecad_mcp.server import mcp
from freecad_mcp.schema import match_tools
tools = mcp.offered_tools()
print(json.dumps({q: [t.name for t in match_tools(tools, q, 5)[0]] for q in json.loads(sys.argv[1])}))
"""


class ToolSearchWordingTests(unittest.TestCase):
    def test_foreign_and_german_wording(self):
        import json

        root = Path(__file__).resolve().parents[1]
        env = {**os.environ, "PYTHONPATH": str(root / "src"), "FREECAD_MCP_TOOLSETS": "search,sheetmetal"}
        run = subprocess.run([sys.executable, "-B", "-c", PROBE, json.dumps(list(QUERIES))], env=env,
                             capture_output=True, text=True, check=True)
        found = json.loads(run.stdout.strip().splitlines()[-1])
        for query, expected in QUERIES.items():
            with self.subTest(query=query):
                self.assertTrue(set(expected) & set(found[query]), found[query])


if __name__ == "__main__":
    unittest.main()
