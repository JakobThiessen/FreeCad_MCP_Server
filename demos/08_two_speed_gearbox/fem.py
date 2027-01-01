"""Tooth-root FEM of demo 8: five-tooth sectors of the virtual spur gears, nominal tooth force at the outer point of single
contact, fixed at the bore and the cuts. Writes one stress picture per gear and fem.json. See README.md.

The results are solver observations, not a strength approval. Tooth flank pressure is not computed here (strength.py).
"""
import asyncio
import base64
import json
import math
import os
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import _demo  # noqa: E402
from gears import Gear  # noqa: E402

P, n1 = 11000.0, 1500.0
T1 = P / (2 * math.pi * n1 / 60)
T2 = T1 * 53 / 25
# name, z, mating z, face width, torque on THIS gear (Nm), inner radius (shaft or bore)
CASES = [("1A", 25, 53, 25.0, T1, 17.5), ("2B", 31, 47, 30.0, T2, 20.0),
         ("3B", 29, 49, 25.0, T2 * 29 / 49, 25.0), ("3A", 47, 31, 30.0, T2 * 47 / 31, 25.0)]
TEETH, STRIP = 5, 0.8


def outline(z, zm, inner):
    """Closed sector outline in XY, loaded tooth centred on +X; returns points and the load strip data."""
    beta = math.radians(15)
    v, vm = z / math.cos(beta) ** 3, zm / math.cos(beta) ** 3
    g = Gear(round(v), beta=0.0, backlash=0.06)
    m = Gear(round(vm), beta=0.0, backlash=0.06)
    a = g.r + m.r
    line = a * math.sin(g.at)
    path = math.sqrt(g.ra ** 2 - g.rb ** 2) + math.sqrt(m.ra ** 2 - m.rb ** 2) - line
    pitch = math.pi * g.mt * math.cos(g.at)
    # outer point of single contact: one base pitch before the other end of the path
    start = math.sqrt(g.ra ** 2 - g.rb ** 2) - path
    rho = start + pitch
    r_load = math.hypot(rho, g.rb)
    inner = min(inner, g.rf - 3 * g.mn)
    flank = g.flank(14)
    r_lo, r_hi = r_load - STRIP / 2, r_load + STRIP / 2
    rest = [p for p in flank[5:] if not r_lo - 0.2 < p[0] < r_hi + 0.2]
    upper = flank[:5] + sorted(rest + [(r_lo, g.half(r_lo)), (r_hi, g.half(r_hi))])
    points = []
    for k in range(-(TEETH // 2), TEETH // 2 + 1):
        c = 2 * math.pi * k / g.z
        tooth = [(rad, c - h) for rad, h in upper] + [(g.ra, c)] + [(rad, c + h) for rad, h in reversed(upper)]
        points += tooth
        if k < TEETH // 2:
            points.append((g.rf, c + math.pi / g.z))
    edge = math.pi / g.z * TEETH
    points = [(g.rf, -edge)] + points + [(g.rf, edge)]
    arc = [(inner, edge - 2 * edge * i / 10) for i in range(11)]
    points += arc
    xy = [(r * math.cos(t), r * math.sin(t)) for r, t in points]
    strip_mid = (r_load * math.cos(g.half(r_load)), r_load * math.sin(g.half(r_load)))
    chord = math.dist((r_lo * math.cos(g.half(r_lo)), r_lo * math.sin(g.half(r_lo))),
                      (r_hi * math.cos(g.half(r_hi)), r_hi * math.sin(g.half(r_hi))))
    strip_mid = ((r_lo * math.cos(g.half(r_lo)) + r_hi * math.cos(g.half(r_hi))) / 2,
                 (r_lo * math.sin(g.half(r_lo)) + r_hi * math.sin(g.half(r_hi))) / 2)
    return g, xy, strip_mid, r_load, inner, chord


async def demo(cad):
    results = {}
    cases = CASES
    for name, z, zm, b, T, inner in cases:
        g, xy, mid, r_load, inner, chord = outline(z, zm, inner)
        F_t = 2000 * T / (z * 2.5 / math.cos(math.radians(15)))
        # normal force on the flank of the virtual spur gear for the same tangential force
        F_n = F_t / math.cos(g.at)
        cad.step(f"tooth root of {name}: sector, constraints, two mesh sizes")
        doc = (await cad("create_document", name=f"FEM_{name}"))["name"]

        async def new(tool, **kw):
            data = await cad(tool, doc_name=doc, **kw)
            return data.get("name") or data["reference"]["object"]

        async def data(tool, **kw):
            return await cad(tool, doc_name=doc, **kw)

        assert len(xy) <= 256, len(xy)  # Draft wire limit
        wire = await new("draft_create_element", name="outline", spec={
            "kind": "wire", "points": [[x, y, 0] for x, y in xy], "closed": True})
        solid = await new("part_extrude", obj_name=wire, vector_x=0, vector_y=0, vector_z=b, name="Sector")

        async def query():
            faces = await data("list_subelements", obj_name=solid, kind="face", limit=256)
            total = faces["total"]
            items = faces.get("matches") or faces.get("subelements") or faces.get("items")
            while len(items) < total:
                more = await data("list_subelements", obj_name=solid, kind="face", limit=256, offset=len(items))
                items += more.get("matches") or more.get("subelements") or more.get("items")
            return items

        items = await query()

        def centre(item):
            for key in ("center_of_mass", "center", "position"):
                if key in item:
                    return item[key]
            return item["geometry"].get("center_of_mass") or item["geometry"].get("position")

        edge = math.pi / g.z * TEETH

        def fixed_face(x, y, zz):
            r, t = math.hypot(x, y), abs(math.atan2(y, x))
            return 0.5 < zz < b - 0.5 and (abs(t - edge) < 2e-3 or r < inner + 0.05)

        def root_face(x, y, zz):
            r, t = math.hypot(x, y), abs(math.atan2(y, x))
            return 0.5 < zz < b - 0.5 and g.rf - 0.2 < r < g.rf + 1.4 and t < 1.6 * math.pi / g.z

        async def pick(cond):
            found = [it.get("selection") or it["reference"] for it in await query() if cond(*centre(it))]
            assert found
            return found

        async def load_face():
            it = min(await query(), key=lambda it: math.dist(centre(it), (mid[0], mid[1], b / 2)))
            return [it.get("selection") or it["reference"]]

        ana = (await data("fem_create_analysis", name="Fuss"))["reference"]["object"]
        await data("fem_set_material", analysis_name=ana, preset="steel")
        await data("fem_add_constraint", analysis_name=ana, kind="fixed", references=await pick(fixed_face))
        pressure = F_n / (b * chord)
        await data("fem_add_constraint", analysis_name=ana, kind="pressure", references=await load_face(), pressure_mpa=pressure)
        runs = []
        for size, fine in ((3.0, 0.6), (3.0, 0.4)):
            mesh = await data("fem_create_mesh", analysis_name=ana, shape_name=solid, max_element_size_mm=size,
                              refine=[{"references": await pick(root_face), "element_size_mm": fine}])
            job = (await data("fem_solve", analysis_name=ana))["job_id"]
            while True:
                status = await data("fem_solve_status", job_id=job)
                if status["status"] != "running":
                    break
                await asyncio.sleep(1)
            res = await data("fem_get_results", analysis_name=ana)
            runs.append({"fine_mm": fine, "mesh": {k: v for k, v in mesh.items() if k in ("node_count", "element_count", "nodes", "volumes")},
                         "vm": res["max_von_mises_mpa"], "u": res["max_displacement_mm"], "reaction": res.get("reaction_sum_n")})
            print(f"  fine {fine} mm: von Mises {res['max_von_mises_mpa']['value']:.0f} MPa", flush=True)
        shown = await cad.session.call_tool("fem_show_results", {"doc_name": doc, "analysis_name": ana, "view": "top",
                                                                 "width": 1000, "height": 800, "deformation_scale": 0,
                                                                 "keep_visible": True})
        png = next(item.data for item in shown.content if getattr(item, "type", "") == "image")
        (cad.out / f"fem_{name}.png").write_bytes(base64.b64decode(png))
        await cad("save_document_safe", doc_name=doc, path=cad.path(f"fem_{name}.FCStd"))
        results[name] = {"z": z, "zv": g.z, "b": b, "T_Nm": T, "Ft_N": F_t, "Fn_N": F_n, "pressure_MPa": pressure,
                         "r_load": r_load, "rf": g.rf, "points": len(xy), "runs": runs}
    (cad.out / "fem.json").write_text(json.dumps(results, indent=1), encoding="utf-8")


if __name__ == "__main__":
    os.environ.setdefault("FREECAD_MCP_TIMEOUT_SECONDS", "3600")
    _demo.run(demo, "Demo 8: tooth root FEM", toolsets="all,fem")
