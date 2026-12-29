"""URDF export of an assembly: one link per component, joints from the assembly joints, meshes in metres.

The zero position of every URDF joint is the pose at export time; limits are shifted accordingly.
"""

import math
import shutil
from xml.sax.saxutils import quoteattr

import FreeCAD

from freecad_ai_bridge.contracts import BridgeError


def _numbers(values):
    return " ".join(f"{(0.0 if abs(value) < 1e-12 else value):.9g}" for value in values)


def _origin(placement):
    yaw, pitch, roll = placement.Rotation.toEuler()
    return (f'<origin xyz="{_numbers(v / 1000 for v in placement.Base)}" '
            f'rpy="{_numbers(math.radians(v) for v in (roll, pitch, yaw))}"/>')


def _inertial(shape, density):
    """mass (kg), centre (mm) and inertia tensor about it (kg m^2) of all solids of a shape."""
    solids = shape.Solids
    volume = sum(solid.Volume for solid in solids)
    if volume <= 0:
        raise BridgeError("invalid_geometry", "Every component needs a solid for URDF mass properties")
    centre = FreeCAD.Vector()
    for solid in solids:
        centre += solid.CenterOfMass * (solid.Volume / volume)
    tensor = [[0.0] * 3 for _ in range(3)]
    for solid in solids:
        matrix = solid.MatrixOfInertia
        own = [[matrix.A11, matrix.A12, matrix.A13], [matrix.A21, matrix.A22, matrix.A23], [matrix.A31, matrix.A32, matrix.A33]]
        shift = solid.CenterOfMass - centre
        for i in range(3):
            for j in range(3):
                parallel = solid.Volume * ((shift.dot(shift) if i == j else 0.0) - shift[i] * shift[j])
                tensor[i][j] += (own[i][j] + parallel) * density * 1e-15  # mm^5 * kg/m^3
    return volume * density * 1e-9, centre, tensor


def _current(first, second):
    """(angle in degrees, distance in mm) of the second joint frame relative to the first, about and along its Z."""
    x = second["x"]
    y = first["z"].cross(first["x"])
    return math.degrees(math.atan2(x.dot(y), x.dot(first["x"]))), (second["origin"] - first["origin"]).dot(first["z"])


def export_urdf(document, assembly, target, density, overwrite):
    import MeshPart

    from freecad_ai_bridge import assembly_ops

    if isinstance(density, bool) or not isinstance(density, (int, float)) or not 0 < density <= 30000:
        raise BridgeError("invalid_arguments", "density is in kg/m^3 (0..30000)")
    components = {item.Name: item for item in assembly.Group if assembly_ops._is_component(item)}
    group = assembly_ops._joint_group(assembly)
    grounded = [item.ObjectToGround.Name for item in group.Group
                if getattr(item, "ObjectToGround", None) is not None]
    if len(grounded) != 1 or grounded[0] not in components:
        raise BridgeError("invalid_arguments", "URDF needs exactly one grounded component as the root link")
    joints = [item for item in group.Group if hasattr(item, "JointType") and not item.Suppressed]
    edges = []
    for joint in joints:
        first, second = assembly_ops._reference_data(joint.Reference1), assembly_ops._reference_data(joint.Reference2)
        if joint.JointType not in ("Fixed", "Revolute", "Slider"):
            raise BridgeError("unsupported_feature", f"URDF export knows fixed, revolute and slider joints, not {joint.JointType} "
                                                     f"('{joint.Name}')")
        if not first or not second:
            raise BridgeError("invalid_reference", f"Joint '{joint.Name}' is not connected")
        edges.append((joint, first["component"], second["component"]))
    order, frames, open_edges = [], {grounded[0]: FreeCAD.Placement()}, list(edges)
    while open_edges:
        found = next((edge for edge in open_edges if (edge[1] in frames) != (edge[2] in frames)), None)
        if found is None:
            raise BridgeError("unsupported_feature", "URDF needs a tree: remove joint loops and joints between unconnected parts")
        open_edges.remove(found)
        joint, one, two = found
        parent, child = (one, two) if one in frames else (two, one)
        first, second = assembly_ops._connector(assembly, joint, 1), assembly_ops._connector(assembly, joint, 2)
        connector = first if child == one else second
        z, x = connector["z"], connector["x"]
        frames[child] = FreeCAD.Placement(connector["origin"], FreeCAD.Rotation(x, z.cross(x), z, "ZXY"))
        order.append((joint, parent, child, first, second, parent == one))
    missing = sorted(set(components) - set(frames))
    if missing:
        raise BridgeError("invalid_arguments", f"Components without a joint to the root: {missing}")

    meshes = target.with_name(target.stem + "_meshes")
    if meshes.exists() and not overwrite:
        raise BridgeError("file_exists", f"{meshes.name} already exists; use overwrite=true")
    outer = assembly.getGlobalPlacement()
    lines = ['<?xml version="1.0"?>', f'<robot name={quoteattr(assembly.Label)}>']
    staged = meshes.with_name(meshes.name + ".new")
    shutil.rmtree(staged, ignore_errors=True)
    staged.mkdir()
    try:
        for name, component in components.items():
            import Part

            shape = Part.getShape(component).copy()
            shape.Placement = outer.multiply(shape.Placement)
            shape.Placement = frames[name].inverse().multiply(shape.Placement)
            mass, centre, tensor = _inertial(shape, density)
            metres = FreeCAD.Matrix()
            metres.scale(0.001, 0.001, 0.001)
            mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.1, AngularDeflection=0.5)
            mesh.transform(metres)
            mesh.write(str(staged / f"{name}.stl"))
            geometry = f'<geometry><mesh filename="{meshes.name}/{name}.stl"/></geometry>'
            lines += [f'  <link name={quoteattr(name)}>',
                      f'    <inertial><origin xyz="{_numbers(v / 1000 for v in centre)}"/><mass value="{mass:.9g}"/>',
                      f'      <inertia ixx="{tensor[0][0]:.9g}" ixy="{tensor[0][1]:.9g}" ixz="{tensor[0][2]:.9g}" '
                      f'iyy="{tensor[1][1]:.9g}" iyz="{tensor[1][2]:.9g}" izz="{tensor[2][2]:.9g}"/></inertial>',
                      f'    <visual>{geometry}</visual>', f'    <collision>{geometry}</collision>', '  </link>']
        for joint, parent, child, first, second, forward in order:
            angle, distance = _current(first, second)
            kind, limit = "fixed", None
            if joint.JointType == "Revolute":
                kind = "continuous"
                if joint.EnableAngleMin and joint.EnableAngleMax:
                    kind, limit = "revolute", [math.radians(joint.AngleMin.Value - angle), math.radians(joint.AngleMax.Value - angle)]
            elif joint.JointType == "Slider":
                if not (joint.EnableLengthMin and joint.EnableLengthMax):
                    raise BridgeError("invalid_arguments", f"Set length_min and length_max on slider '{joint.Name}' (URDF needs them)")
                kind, limit = "prismatic", [(joint.LengthMin.Value - distance) / 1000, (joint.LengthMax.Value - distance) / 1000]
            if limit and not forward:
                limit = [-limit[1], -limit[0]]
            lines += [f'  <joint name={quoteattr(joint.Name)} type="{kind}">',
                      f'    <parent link={quoteattr(parent)}/><child link={quoteattr(child)}/>',
                      "    " + _origin(frames[parent].inverse().multiply(frames[child]))]
            if kind != "fixed":
                lines.append('    <axis xyz="0 0 1"/>')
            if limit:
                lines.append(f'    <limit lower="{limit[0]:.9g}" upper="{limit[1]:.9g}" effort="100" velocity="1"/>')
            lines.append('  </joint>')
        lines.append("</robot>\n")
        shutil.rmtree(meshes, ignore_errors=True)
        staged.rename(meshes)
    finally:
        shutil.rmtree(staged, ignore_errors=True)
    target.write_text("\n".join(lines), encoding="utf-8")
    return {"links": len(components), "joints": len(order), "root": grounded[0], "mesh_directory": str(meshes)}
