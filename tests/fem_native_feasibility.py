"""Stage 15a native feasibility gate: Gmsh + CalculiX cantilever vs. analytic deflection.

Run headless in its own process (never the user's GUI session), outputs go to a temp dir:

    freecadcmd.exe tests/fem_native_feasibility.py

Exits non-zero on failure. Uses the FreeCAD FEM API directly; this is a runtime probe, not an MCP workflow.
Contract finding (15a): plain numbers for Force are read in base units (mN) -> always pass quantities as "1000 N".
"""
import os
import shutil
import sys
import tempfile
import traceback

import FreeCAD
import ObjectsFem
from femmesh import gmshtools
from femtools import ccxtools

L, B, H, F, E, NU = 1000.0, 100.0, 100.0, 1000.0, 210000.0, 0.3   # mm, N, MPa
TOLERANCE = 0.03   # beam theory vs. 2nd-order tet mesh incl. shear (observed 0.3 %)


def main() -> int:
    out = tempfile.mkdtemp(prefix="fem15a_")
    try:
        doc = FreeCAD.newDocument("fem15a")
        box = doc.addObject("Part::Box", "Box")
        box.Length, box.Width, box.Height = L, B, H
        doc.recompute()
        analysis = ObjectsFem.makeAnalysis(doc, "Analysis")
        solver = ObjectsFem.makeSolverCalculiXCcxTools(doc, "Solver")
        solver.AnalysisType, solver.GeometricalNonlinearity, solver.WorkingDir = "static", "linear", out
        analysis.addObject(solver)
        mat = ObjectsFem.makeMaterialSolid(doc, "Mat")
        card = mat.Material
        card.update({"Name": "Steel", "YoungsModulus": f"{E} MPa", "PoissonRatio": str(NU), "Density": "7850 kg/m^3"})
        mat.Material = card
        analysis.addObject(mat)
        fixed = ObjectsFem.makeConstraintFixed(doc, "Fixed")
        fixed.References = [(box, "Face1")]
        analysis.addObject(fixed)
        force = ObjectsFem.makeConstraintForce(doc, "Force")
        force.References = [(box, "Face2")]
        force.Force = f"{F} N"
        force.Direction = (box, ["Edge1"])   # along z -> bending
        analysis.addObject(force)
        mesh = ObjectsFem.makeMeshGmsh(doc, "Mesh")
        mesh.Shape = box
        mesh.CharacteristicLengthMax = 12.5
        mesh.ElementOrder = "2nd"
        analysis.addObject(mesh)
        doc.recompute()

        gmshtools.GmshTools(mesh).create_mesh()
        assert mesh.FemMesh.VolumeCount > 1000, f"mesh too small: {mesh.FemMesh.VolumeCount}"
        doc.recompute()

        fea = ccxtools.FemToolsCcx(analysis, solver)
        fea.update_objects()
        fea.setup_working_dir(out)
        fea.setup_ccx()
        fea.write_inp_file()
        fea.ccx_run()
        fea.load_results()
        results = [o for o in doc.Objects if hasattr(o, "DisplacementVectors") and len(o.DisplacementVectors)]
        assert results, "no result object"
        measured = max(abs(v.Length) for v in results[0].DisplacementVectors)
        analytic = F * L ** 3 / (3 * E * (B * H ** 3 / 12.0))
        deviation = abs(measured - analytic) / analytic
        print(f"FEM15A nodes={mesh.FemMesh.NodeCount} tets={mesh.FemMesh.VolumeCount} "
              f"measured_mm={measured:.5f} analytic_mm={analytic:.5f} deviation={deviation:.4f}")
        assert deviation <= TOLERANCE, f"deviation {deviation:.4f} > {TOLERANCE}"
        print("FEM15A_PASS")
        return 0
    except Exception:  # noqa: BLE001 - gate reports any failure
        traceback.print_exc()
        print("FEM15A_FAIL")
        return 1
    finally:
        shutil.rmtree(out, ignore_errors=True)


code = main()
sys.stdout.flush()
os._exit(code)
