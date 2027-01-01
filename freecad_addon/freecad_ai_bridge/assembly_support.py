"""Internal helpers of assembly_ops; the public operations stay there."""

import json
import math
import re
import sys
import time
import FreeCAD
from freecad_ai_bridge import cancel
from freecad_ai_bridge.contracts import BridgeError, exact_bounds


# Couplings between two moving parts; distance = first radius / rack pinion radius / screw pitch, distance2 = second radius.
COUPLING_JOINTS = {"rack_pinion": 1, "screw": 1, "gears": 2, "belt": 2}


MAX_MOTION_STEPS = 72


JOINT_DOF = {"Fixed": 0, "Revolute": 1, "Cylindrical": 2, "Slider": 1, "Ball": 3, "Parallel": 4, "Angle": 5}


MAX_DISTANCE = 1e6


MAX_POSITION = 1e6


MOTION_SECONDS = 540.0  # a motion check ends itself before the 600 s call limit (LONG_CALLS)


_SUBELEMENT = re.compile(r"(Face|Edge|Vertex)[1-9][0-9]*\Z")


def _load_joint_module():
    assembly_path = FreeCAD.getResourceDir() + "Mod/Assembly"
    if assembly_path not in sys.path:
        sys.path.insert(0, assembly_path)
    try:
        import JointObject
    except Exception as error:
        raise BridgeError("assembly_unavailable", f"Native Assembly workbench is unavailable: {error}") from error
    return JointObject


def _document(doc_name):
    document = FreeCAD.listDocuments().get(doc_name)
    if document is None:
        raise BridgeError("document_not_found", f"Document '{doc_name}' is not open", [{"document": doc_name}])
    return document


def _object(document, name):
    obj = document.getObject(name)
    if obj is None:
        raise BridgeError("object_not_found", f"Object '{name}' is not in '{document.Name}'",
                          [{"document": document.Name, "object": name}])
    return obj


def _migrate_joint_viewproviders(document) -> list:
    """Give Assembly joints created without a GUI proxy their native ViewProvider (GUI only).

    Joints written by bridge versions before 0.11.0 (and by headless sessions) carry no ViewProvider proxy; after reopening, the
    native solver then fails with "'int' object has no attribute 'redrawJointPlacements'". Only the missing proxy is added;
    joint data and the document are unchanged. Returns the names of migrated joints.
    """
    if not FreeCAD.GuiUp:
        return []
    migrated = []
    module = None
    for obj in list(document.Objects):
        proxy = getattr(obj, "Proxy", None)
        kind = type(proxy).__name__
        if kind not in ("Joint", "GroundedJoint") or getattr(obj, "ViewObject", None) is None:
            continue
        module = module or _load_joint_module()
        provider = module.ViewProviderJoint if kind == "Joint" else module.ViewProviderGroundedJoint
        if isinstance(obj.ViewObject.Proxy, provider):
            continue
        provider(obj.ViewObject)
        obj.ViewObject.Proxy.attach(obj.ViewObject)  # a proxy set after load is not attached by FreeCAD
        migrated.append(obj.Name)
    return migrated


def _assembly(document, name):
    assembly = _object(document, name)
    if not assembly.isDerivedFrom("Assembly::AssemblyObject"):
        raise BridgeError("invalid_arguments", f"Object '{name}' is not a native Assembly")
    _migrate_joint_viewproviders(document)
    return assembly


def _joint_group(assembly):
    for item in assembly.Group:
        if item.isDerivedFrom("Assembly::JointGroup"):
            return item
    raise BridgeError("invalid_assembly", f"Assembly '{assembly.Name}' has no JointGroup")


def _is_component(item):
    """Component links of an Assembly: part links and sub-assembly links (Assembly::AssemblyLink is not an App::Link)."""
    return item.isDerivedFrom("App::Link") or item.isDerivedFrom("Assembly::AssemblyLink")


def _component(assembly, name):
    component = _object(assembly.Document, name)
    if component not in assembly.Group or not _is_component(component):
        raise BridgeError("invalid_reference", f"Object '{name}' is not a component of '{assembly.Name}'")
    if component.LinkedObject is None:
        raise BridgeError("unresolved_component", f"Component '{name}' has no resolved source",
                          [{"document": assembly.Document.Name, "object": name}])
    return component


def _joint(assembly, name):
    joint = _object(assembly.Document, name)
    if joint not in _joint_group(assembly).Group or not hasattr(joint, "JointType"):
        raise BridgeError("invalid_reference", f"Object '{name}' is not a joint of '{assembly.Name}'")
    return joint


def _vector(values, label):
    if (not isinstance(values, list) or len(values) != 3 or
            any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
                for value in values)):
        raise BridgeError("invalid_arguments", f"{label} must contain three finite numbers")
    if label.endswith("position") and any(abs(value) > MAX_POSITION for value in values):
        raise BridgeError("invalid_arguments", f"{label} components must not exceed {MAX_POSITION:g} mm")
    return FreeCAD.Vector(*values)


def _rotation(values, label):
    vector = _vector(values, label)
    return FreeCAD.Rotation(vector.z, vector.y, vector.x)


def _placement(position, rotation, position_label="position", rotation_label="rotation"):
    return FreeCAD.Placement(_vector(position, position_label), _rotation(rotation, rotation_label))


def _reference_data(reference):
    if not reference or reference[0] is None:
        return None
    return {"component": reference[0].Name, "subelements": list(reference[1])}


def _placement_data(placement):
    quaternion = placement.Rotation.Q
    return {"position": [placement.Base.x, placement.Base.y, placement.Base.z],
            "quaternion": list(quaternion)}


def _solve(assembly):
    try:
        code = int(assembly.solve(True))
    except Exception as error:
        raise BridgeError("assembly_unsolved", f"Assembly solver failed: {error}") from error
    if code != 0:
        raise BridgeError("assembly_unsolved", f"Assembly solver returned code {code}")
    return code


def _require_subelement(component, subelement):
    # FreeCAD 26.3 no longer rejects unknown subelements when connecting a joint, so check them here.
    try:
        found = component.getSubObject(subelement)
    except Exception:
        found = None
    if found is None or (hasattr(found, "isNull") and found.isNull()):
        raise BridgeError("invalid_joint_reference", f"Component '{component.Name}' has no subelement '{subelement}'")


def _validate_value(joint_type, distance, angle):
    for value, label in ((distance, "distance"), (angle, "angle")):
        _validate_limit(value, label)
        if value is not None and joint_type != label:
            raise BridgeError("invalid_arguments", f"{label} applies only to {label} joints")
    if distance is not None and abs(distance) > MAX_DISTANCE:
        raise BridgeError("invalid_arguments", f"distance must not exceed {MAX_DISTANCE:g} mm")
    if angle is not None and not 0 < angle < 180:
        raise BridgeError("invalid_arguments", "angle must be greater than 0 and less than 180; use a parallel joint instead")


def _connector(assembly, joint, index):
    """Global Z axis and origin of a joint connector, plus the outward normal and a point if it is a planar face."""
    import UtilsAssembly

    reference = joint.Reference1 if index == 1 else joint.Reference2
    placement = joint.Placement1 if index == 1 else joint.Placement2
    frame = UtilsAssembly.getJcsGlobalPlc(placement, reference)
    data = {"z": frame.Rotation.multVec(FreeCAD.Vector(0, 0, 1)), "x": frame.Rotation.multVec(FreeCAD.Vector(1, 0, 0)),
            "origin": frame.Base, "normal": None, "point": None}
    element = reference[1][0] if reference[1] else ""
    if element.split(".")[-1].startswith("Face"):
        face = reference[0].getSubObject(element)
        if type(getattr(face, "Surface", None)).__name__ == "Plane":
            outer = assembly.getGlobalPlacement()
            u, v = face.ParameterRange[0], face.ParameterRange[2]
            data["normal"] = outer.Rotation.multVec(face.normalAt(u, v))
            data["point"] = outer.multVec(face.CenterOfMass)
    return data


def _side(connector):
    """+1 if the connector Z axis points out of its planar face, -1 if it points into it."""
    return 1.0 if connector["z"].dot(connector["normal"]) >= 0 else -1.0


def _orient(assembly, joint, angle):
    """Turn the free part so the solver starts from the wanted orientation.

    FreeCAD's solver cannot leave some start poses (parallel joint at exactly 90 degrees) and still reports success.
    """
    import UtilsAssembly

    parts = [UtilsAssembly.getMovingPart(joint.Reference1), UtilsAssembly.getMovingPart(joint.Reference2)]
    suppressed = joint.Suppressed
    joint.Suppressed = True
    connected = [bool(assembly.isPartConnected(part)) for part in parts]
    joint.Suppressed = suppressed
    if all(connected):
        return
    moving = 0 if connected[1] else 1
    ends = [_connector(assembly, joint, 1), _connector(assembly, joint, 2)]
    fixed, free = ends[1 - moving], ends[moving]
    planar = fixed["normal"] is not None and free["normal"] is not None
    if joint.JointType == "Angle":
        native = angle if not planar or _side(fixed) * _side(free) > 0 else 180.0 - angle
        axis = fixed["z"].cross(free["z"])
        if axis.Length < 1e-7:
            axis = fixed["x"]
        target = FreeCAD.Rotation(axis, native).multVec(fixed["z"])
    else:
        alignment = fixed["z"].dot(free["z"])
        if abs(alignment) > 1e-6:
            target = fixed["z"] * (1.0 if alignment > 0 else -1.0)
        elif planar:  # exactly crosswise: let the faces look at each other
            target = fixed["normal"] * -_side(free)
        else:
            target = fixed["z"]
    turn = FreeCAD.Rotation(free["z"], target)
    if turn.Angle < 1e-9:
        return
    outer = assembly.getGlobalPlacement()
    move = FreeCAD.Placement(free["origin"] - turn.multVec(free["origin"]), turn)
    for part in [parts[moving]] + list(assembly.getDownstreamParts(parts[moving], joint)):
        part.Placement = outer.inverse() * move * outer * part.Placement


def _apply_value(assembly, joint, distance, angle, first=None):
    """Set the joint value. For planar faces: distance along the outward normal, angle between outward normals."""
    if distance is None and angle is None:
        return
    ends = [_connector(assembly, joint, 1), _connector(assembly, joint, 2)]
    planar = all(end["normal"] is not None for end in ends)
    if distance is not None:
        if planar:
            facing = ends[0]["normal"].dot(ends[1]["normal"]) < 0
            swapped = first is not None and joint.Reference1[0] is not first
            joint.Distance = _side(ends[0]) * (-distance if swapped and not facing else distance)
        else:
            joint.Distance = distance
    else:
        joint.Angle = angle if not planar or _side(ends[0]) * _side(ends[1]) > 0 else 180.0 - angle


def _require_satisfied(assembly, joint, angle):
    """The solver can report success without meeting the joint, so measure planar faces."""
    if joint.Suppressed or joint.JointType not in ("Distance", "Parallel", "Angle"):
        return
    ends = [_connector(assembly, joint, 1), _connector(assembly, joint, 2)]
    if any(end["normal"] is None for end in ends):
        return
    first, second = ends
    between = math.degrees(first["normal"].getAngle(second["normal"]))
    if joint.JointType == "Angle":
        failed = angle is not None and abs(between - angle) > 0.05
    else:
        failed = min(between, 180.0 - between) > 0.05
        if not failed and joint.JointType == "Distance":
            gap = (second["point"] - first["point"]).dot(first["normal"])
            failed = abs(gap - _side(first) * joint.Distance.Value) > 0.001
    if failed:
        raise BridgeError("assembly_unsolved",
                          f"The solver did not satisfy the {joint.JointType} joint; other joints of the part may forbid it")


LIMIT_TOLERANCE = 0.001  # mm or degrees


def _limit_state(joint, previous=None):
    """Position of a limited joint: connector 2 seen from connector 1, as the solver's limits measure it.

    previous: the angle of the step before, so that a motion keeps counting past 180 degrees. None without limits.
    """
    enabled = {key: getattr(joint, "Enable" + prop) for key, prop in
               (("length_min", "LengthMin"), ("length_max", "LengthMax"), ("angle_min", "AngleMin"), ("angle_max", "AngleMax"))}
    if not any(enabled.values()) or joint.Suppressed or joint.Reference1 is None or joint.Reference2 is None:
        return None
    import UtilsAssembly

    first = UtilsAssembly.getJcsGlobalPlc(joint.Placement1, joint.Reference1)
    second = UtilsAssembly.getJcsGlobalPlc(joint.Placement2, joint.Reference2)
    relative = first.inverse().multiply(second)
    x = relative.Rotation.multVec(FreeCAD.Vector(1, 0, 0))
    angle = math.degrees(math.atan2(x.y, x.x))
    low = joint.AngleMin.Value if enabled["angle_min"] else None
    high = joint.AngleMax.Value if enabled["angle_max"] else None
    if previous is not None:
        angle += 360.0 * round((previous - angle) / 360.0)
    elif low is not None and high is not None:  # the same pose a full turn away may be inside the range
        angle += 360.0 * math.ceil((low - LIMIT_TOLERANCE - angle) / 360.0)
        if angle > high + LIMIT_TOLERANCE and angle - high > low - (angle - 360.0):
            angle -= 360.0
    state = {"angle_deg": angle, "length_mm": relative.Base.z, "exceeded": {}}
    for kind, value, minimum, maximum in (
            ("angle", angle, low, high),
            ("length", relative.Base.z, joint.LengthMin.Value if enabled["length_min"] else None,
             joint.LengthMax.Value if enabled["length_max"] else None)):
        if minimum is not None and value < minimum - LIMIT_TOLERANCE:
            state["exceeded"][kind] = {"value": round(value, 4), "min": minimum}
        elif maximum is not None and value > maximum + LIMIT_TOLERANCE:
            state["exceeded"][kind] = {"value": round(value, 4), "max": maximum}
    return state


def _limit_states(assembly, previous=None):
    """{joint Name: state} of every active joint that has limits."""
    states = {}
    for joint in _joint_group(assembly).Group:
        if hasattr(joint, "JointType"):
            state = _limit_state(joint, (previous or {}).get(joint.Name, {}).get("angle_deg"))
            if state is not None:
                states[joint.Name] = state
    return states


def _limit_text(name, kind, data):
    bound = f"minimum {data['min']:g}" if "min" in data else f"maximum {data['max']:g}"
    unit = "degrees" if kind == "angle" else "mm"
    return f"joint '{name}': {kind} {data['value']:g} {unit} passes the {bound}"


def _joint_value(assembly, joint):
    if joint.JointType not in ("Distance", "Angle"):
        return {}
    ends = [] if joint.Suppressed or joint.Reference1 is None or joint.Reference2 is None else [
        _connector(assembly, joint, 1), _connector(assembly, joint, 2)]
    planar = bool(ends) and all(end["normal"] is not None for end in ends)
    if joint.JointType == "Distance":
        return {"distance": joint.Distance.Value * (_side(ends[0]) if planar else 1.0)}
    value = joint.Angle.Value
    return {"angle": value if not planar or _side(ends[0]) * _side(ends[1]) > 0 else 180.0 - value}


def _joint_dof(joint):
    if joint.JointType != "Distance":
        return JOINT_DOF.get(joint.JointType)
    # Only the plane-to-plane case is known; other element pairs leave a different number of freedoms.
    planes = 0
    for reference in (joint.Reference1, joint.Reference2):
        element = reference[1][0].split(".")[-1] if reference and reference[0] is not None and reference[1] else ""
        if element.startswith("Face"):
            shape = reference[0].getSubObject(reference[1][0])
            planes += type(getattr(shape, "Surface", None)).__name__ == "Plane"
    return 3 if planes == 2 else None


def _validate_limit(value, label):
    if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)):
        raise BridgeError("invalid_arguments", f"{label} must be a finite number or null")


def _validate_limits(joint_type, length_min, length_max, angle_min, angle_max):
    for value, label in ((length_min, "length_min"), (length_max, "length_max"),
                         (angle_min, "angle_min"), (angle_max, "angle_max")):
        _validate_limit(value, label)
    if length_min is not None and length_max is not None and length_min > length_max:
        raise BridgeError("invalid_arguments", "length_min must not exceed length_max")
    if angle_min is not None and angle_max is not None and angle_min > angle_max:
        raise BridgeError("invalid_arguments", "angle_min must not exceed angle_max")
    if (length_min is not None or length_max is not None) and joint_type not in {"slider", "cylindrical"}:
        raise BridgeError("invalid_arguments", "Length limits apply only to Slider and Cylindrical joints")
    if (angle_min is not None or angle_max is not None) and joint_type not in {"revolute", "cylindrical"}:
        raise BridgeError("invalid_arguments", "Angle limits apply only to Revolute and Cylindrical joints")


def _apply_limits(joint, length_min, length_max, angle_min, angle_max):
    joint.EnableLengthMin = length_min is not None
    joint.EnableLengthMax = length_max is not None
    joint.EnableAngleMin = angle_min is not None
    joint.EnableAngleMax = angle_max is not None
    if length_min is not None:
        joint.LengthMin = length_min
    if length_max is not None:
        joint.LengthMax = length_max
    if angle_min is not None:
        joint.AngleMin = angle_min
    if angle_max is not None:
        joint.AngleMax = angle_max


def _tree_dof(components, grounded, edges):
    if not components or len(grounded) != 1 or not grounded.issubset(components):
        return None, "Exact DoF requires exactly one grounded component."
    parent = {name: name for name in components}

    def find(name):
        while parent[name] != name:
            parent[name] = parent[parent[name]]
            name = parent[name]
        return name

    total = 0
    for first, second, dof in edges:
        if first not in parent or second not in parent or dof is None:
            return None, "Exact DoF is unavailable for unresolved or unsupported joint references."
        root1, root2 = find(first), find(second)
        if root1 == root2:
            return None, "Exact DoF is unavailable for assemblies with joint loops or overconstraints."
        parent[root2] = root1
        total += dof
    if len(edges) != len(components) - 1 or len({find(name) for name in components}) != 1:
        return None, "Exact DoF requires a fully connected, acyclic joint tree."
    return total, None


def _drive(assembly, drive):
    """One checked motion drive: component, straight move and turn (angle in degrees about a unit axis through center)."""
    if not isinstance(drive, dict) or set(drive) - {"component", "translate", "rotate"}:
        raise BridgeError("invalid_arguments", "every motion drive takes component and translate and/or rotate")
    component = _component(assembly, drive.get("component") or "")
    translate, rotate = drive.get("translate"), drive.get("rotate")
    if translate is None and rotate is None:
        raise BridgeError("invalid_arguments", "every motion drive needs translate and/or rotate")
    result = {"component": component, "angle": 0.0, "axis": FreeCAD.Vector(0, 0, 1), "center": FreeCAD.Vector(),
              "move": _vector(translate, "motion.translate") if translate is not None else FreeCAD.Vector()}
    if rotate is not None:
        if not isinstance(rotate, dict) or set(rotate) != {"axis", "center", "angle"} or type(rotate["angle"]) not in (int, float) \
                or not math.isfinite(rotate["angle"]) or abs(rotate["angle"]) > 3600:
            raise BridgeError("invalid_arguments", "motion.rotate takes axis, center and angle (degrees, at most 3600)")
        axis = _vector(rotate["axis"], "motion.rotate.axis")
        if axis.Length < 1e-9:
            raise BridgeError("invalid_arguments", "motion.rotate.axis must not be zero")
        result.update(angle=float(rotate["angle"]), axis=axis.normalize(),
                      center=_vector(rotate["center"], "motion.rotate.center"))
    return result


def _placements(drive, steps):
    """Placement per step, starting at the current pose."""
    start = drive["component"].Placement.copy()
    placements = []
    for step in range(steps + 1):
        part = step / steps
        placement = start.copy()
        if drive["angle"]:
            turn = FreeCAD.Placement(FreeCAD.Vector(), FreeCAD.Rotation(drive["axis"], drive["angle"] * part), drive["center"])
            placement = turn.multiply(placement)
        placement.Base = placement.Base + drive["move"] * part
        placements.append(placement)
    return placements


def _guide(assembly, joints, name, kinds, coupling):
    """(unit axis, point) in assembly coordinates of how a component is guided: its own joint of these kinds, else the coupling."""
    for joint in [item for item in joints if item.JointType.lower() in kinds] + [coupling]:
        for index, reference in ((1, joint.Reference1), (2, joint.Reference2)):
            data = _reference_data(reference)
            if data and data["component"] == name:
                connector = _connector(assembly, joint, index)
                inverse = assembly.getGlobalPlacement().inverse()
                return inverse.Rotation.multVec(connector["z"]).normalize(), inverse.multVec(connector["origin"])
    return None


def _follow(assembly, drives):
    """Drives that gears, belt, rack_pinion and screw joints add to the given ones (FreeCAD's solver does not move them)."""
    import Part

    joints = [item for item in _joint_group(assembly).Group if hasattr(item, "JointType") and not item.Suppressed]
    couplings = [item for item in joints if item.JointType.lower().replace("rackpinion", "rack_pinion") in COUPLING_JOINTS]
    grounded = {item.ObjectToGround.Name for item in _joint_group(assembly).Group
                if hasattr(item, "ObjectToGround") and item.ObjectToGround is not None}
    done = {drive["component"].Name for drive in drives}
    queue, added, report, warnings = list(drives), [], [], []
    while queue:
        driver = queue.pop(0)
        for joint in couplings:
            kind = joint.JointType.lower().replace("rackpinion", "rack_pinion")
            ends = [(_reference_data(joint.Reference1) or {}).get("component"), (_reference_data(joint.Reference2) or {}).get("component")]
            name = driver["component"].Name
            if name not in ends or None in ends:
                continue
            index = ends.index(name)
            other = ends[1 - index]
            if other in done or other in grounded:
                continue
            component = _component(assembly, other)
            follower = {"component": component, "angle": 0.0, "axis": driver["axis"], "center": FreeCAD.Vector(), "move": FreeCAD.Vector()}
            turns, moves = bool(driver["angle"]), driver["move"].Length > 1e-9
            if kind in ("gears", "belt") and turns:
                axis, center = _guide(assembly, joints, other, ("revolute", "cylindrical"), joint)
                if abs(axis.dot(driver["axis"])) < 0.999:
                    warnings.append(f"{joint.Label}: the axes are not parallel; '{other}' was not turned")
                    continue
                radii = (float(joint.Distance), float(joint.Distance2))
                sign = -1.0 if kind == "gears" else 1.0
                follower.update(angle=sign * driver["angle"] * radii[index] / radii[1 - index], center=center)
            elif kind == "rack_pinion" and (turns or moves):
                radius = float(joint.Distance)
                if turns:
                    slide, _point = _guide(assembly, joints, other, ("slider", "cylindrical"), joint)
                    axis, center, rack = driver["axis"], driver["center"], component
                else:
                    slide = FreeCAD.Vector(driver["move"]).normalize()
                    axis, center = _guide(assembly, joints, other, ("revolute", "cylindrical"), joint)
                    rack = driver["component"]
                toward = axis.cross(slide)
                if toward.Length < 1e-6:
                    warnings.append(f"{joint.Label}: rack and pinion axis are parallel; '{other}' was not moved")
                    continue
                toward.normalize()
                if toward.dot(Part.getShape(rack).BoundBox.Center - center) < 0:
                    toward = -toward
                rim = axis.cross(toward * radius)   # velocity of the pitch point per radian of the pinion
                if turns:
                    follower["move"] = slide * (rim.dot(slide) * math.radians(driver["angle"]))
                else:
                    follower.update(axis=axis, center=center, angle=math.degrees(driver["move"].dot(rim) / rim.dot(rim)))
            elif kind == "screw" and turns:     # right-hand thread
                follower["move"] = driver["axis"] * (-float(joint.Distance) * driver["angle"] / 360.0)
            elif kind == "screw" and moves:
                axis, center = _guide(assembly, joints, other, ("revolute", "cylindrical"), joint)
                follower.update(axis=axis, center=center, angle=-360.0 * driver["move"].dot(axis) / float(joint.Distance))
            else:
                continue
            done.add(other)
            added.append(follower)
            queue.append(follower)
            entry = {"component": other, "joint": joint.Name}
            if follower["angle"]:
                entry["rotate_deg"] = round(follower["angle"], 4)
            if follower["move"].Length > 1e-9:
                entry["translate_mm"] = [round(value, 4) for value in follower["move"]]
            report.append(entry)
    return added, report, warnings


def _sweep_collisions(document, assembly, motion, contact_tolerance, volume_tolerance):
    """Check every step of a motion, then put every component back."""
    if not isinstance(motion, dict) or set(motion) - {"drives", "steps", "gif_path", "max_seconds",
                                                          "solver", "clearance", "trace"} or not isinstance(motion.get("drives"), list) \
            or not 1 <= len(motion["drives"]) <= 8:
        raise BridgeError("invalid_arguments", "motion takes drives (1..8) and steps")
    steps = motion.get("steps", 12)
    if type(steps) is not int or not 1 <= steps <= MAX_MOTION_STEPS:
        raise BridgeError("invalid_arguments", f"motion needs steps 1..{MAX_MOTION_STEPS}")
    given = [_drive(assembly, drive) for drive in motion["drives"]]
    if len({drive["component"].Name for drive in given}) != len(given):
        raise BridgeError("invalid_arguments", "every component may be driven only once")
    followers, coupled, coupling_warnings = _follow(assembly, given)
    from freecad_ai_bridge import motion_study

    study = motion_study.Study(assembly, motion, given + followers, steps)
    fine = study.increments     # the solver walks in smaller increments than the checked steps
    drives = [(drive["component"], _placements(drive, steps * fine)) for drive in given + followers]
    before = {item.Name: item.Placement.copy() for item in assembly.Group if _is_component(item)}
    colliding, unsolved, beyond = [], [], []
    budget = motion.get("max_seconds", MOTION_SECONDS)
    if type(budget) not in (int, float) or not 0 < budget <= MOTION_SECONDS:
        raise BridgeError("invalid_arguments", f"motion.max_seconds takes 0..{MOTION_SECONDS:g}")
    deadline, checked, limits = time.monotonic() + budget, 0, {}
    animation = None
    if motion.get("gif_path") is not None:
        from freecad_ai_bridge.view_ops import Animation

        animation = Animation(document.Name, motion["gif_path"])
    try:
        study.__enter__()
        for index in range(steps + 1):
            cancel.checkpoint(done=checked)
            if index and time.monotonic() > deadline:  # a running check cannot be cancelled, so it ends itself
                break
            if study.solver:
                for number in range((index - 1) * fine + 1 if index else 0, index * fine + 1):
                    reason = study.solve({component.Name: placements[number] for component, placements in drives})
                    if reason:
                        study.failure = {"step": index, "fraction": number / (steps * fine), "reason": reason}
                        break
                if study.failure:   # going on from a broken pose would be guessing
                    unsolved.append(index)
                    break
                checked += 1
            else:
                checked += 1
                for component, placements in drives:
                    component.Placement = placements[index]
                document.recompute()
                try:
                    _solve(assembly)
                except BridgeError:
                    unsolved.append(index)
            study.record(index)
            limits = _limit_states(assembly, limits)
            passed = [{"joint": name, "kind": kind, "value": data["value"]} for name, state in limits.items()
                      for kind, data in state["exceeded"].items()]
            if passed:
                beyond.append({"step": index, "fraction": index / steps, "joints": passed})
            if animation:
                animation.frame()
            hits = [pair for pair in _collision_pairs(assembly, contact_tolerance, volume_tolerance, True) if pair["interference"]]
            if hits:
                colliding.append({"step": index, "fraction": index / steps,
                                  "interferences": [{"first": pair["first"], "second": pair["second"],
                                                     "intersection_volume": pair["intersection_volume"]} for pair in hits]})
    finally:
        study.__exit__()
        for name, placement in before.items():
            document.getObject(name).Placement = placement
        document.recompute()
        if study.solver:    # re-activated couplings make that recompute solve once more: put the parts back again
            for name, placement in before.items():
                document.getObject(name).Placement = placement
                document.getObject(name).purgeTouched()
            assembly.purgeTouched()
    complete = checked == steps + 1
    coupling_warnings = [*coupling_warnings, *study.warnings]
    if study.failure:
        coupling_warnings = [*coupling_warnings, f"The solver failed in step {study.failure['step']} (solver_failure); "
                             "later steps were not checked"]
    elif not complete:
        coupling_warnings = [*coupling_warnings, f"Stopped after {budget:g} s with {checked} of {steps + 1} steps checked; use "
                             "fewer steps or a shorter part of the motion"]
    if beyond:
        coupling_warnings = [*coupling_warnings, "The motion passes joint limits (limit_violations); drives do not stop there"]
    result = {"driven": [drive["component"].Name for drive in given], "coupled": coupled, "steps_checked": checked,
              "complete": complete, "colliding_steps": colliding, "unsolved_steps": unsolved, "limit_violations": beyond,
              "within_limits": not beyond, "collision_free": complete and not colliding and not unsolved,
              "coupling_warnings": coupling_warnings}
    result.update(study.result())
    if animation and checked:
        result["animation"] = animation.save()
    return result


LARGE_ASSEMBLY = 20  # above this many components, pairs with separate bounding boxes get a lower bound instead of the distance


def _box_gap(first, second):
    """Distance between two bounding boxes: never larger than the distance between the shapes."""
    gaps = [max(low1 - high2, low2 - high1, 0.0) for low1, high1, low2, high2 in (
        (first.XMin, first.XMax, second.XMin, second.XMax), (first.YMin, first.YMax, second.YMin, second.YMax),
        (first.ZMin, first.ZMax, second.ZMin, second.ZMax))]
    return math.sqrt(sum(gap * gap for gap in gaps))


def _collision_pairs(assembly, contact_tolerance, volume_tolerance, only_interference=False, between=None):
    components = [_component(assembly, item.Name) for item in assembly.Group if _is_component(item)]
    first_group, second_group = (set(group) for group in between or ((), ()))
    shapes = []
    for component in components:
        if between and component.Name not in first_group | second_group:
            continue
        shape = getattr(component, "Shape", None)
        if shape is None or shape.isNull():
            raise BridgeError("invalid_geometry", f"Component '{component.Name}' has no resolved Shape")
        shapes.append((component.Name, shape, exact_bounds(shape)))  # a smaller tessellation box would hide overlaps
    bounded = only_interference or len(shapes) > LARGE_ASSEMBLY
    pairs = []
    for index, (first, shape, box) in enumerate(shapes):
        cancel.checkpoint()
        for second, other, other_box in shapes[index + 1:]:
            if between and (first in first_group) == (second in first_group):
                continue
            gap = _box_gap(box, other_box)
            separate = gap > contact_tolerance
            if separate and bounded:
                if not only_interference:
                    pairs.append({"first": first, "second": second, "distance": gap, "distance_is_lower_bound": True,
                                  "intersection_volume": 0.0, "interference": False, "contact": False})
                continue
            volume = 0.0
            if not separate:
                common = shape.common(other)
                volume = float(common.Volume) if not common.isNull() else 0.0
            pair = {"first": first, "second": second, "intersection_volume": volume, "interference": volume > volume_tolerance}
            if not only_interference:
                pair["distance"] = 0.0 if volume > volume_tolerance else float(shape.distToShape(other)[0])
                pair["contact"] = volume <= volume_tolerance and pair["distance"] <= contact_tolerance
            pairs.append(pair)
    return pairs


# --- Bill of materials (native Assembly::BomObject; M2, design after pull request 3 by calebcsimmons) ---

DEFAULT_BOM_COLUMNS = ["Index", "Name", "Quantity", ".PartNumber", ".Manufacturer", ".Description", ".Material",
                       ".Supplier", ".SupplierURL", ".UnitCost", ".Currency", ".DatasheetURL", ".ProcurementStatus"]


MAX_BOM_ROWS = 5000


EXPLODE_MODES = ("radial", "axis", "manual")


EXPLODE_MAX_OFFSET = 1e5


_EXPLODED_PROPERTIES = ("MCPExplodedAssembly", "MCPExplodedSpec", "MCPExplodedOffsets")


def _stored_offsets(feature):
    """{component Name: Vector} of an MCP exploded-view feature, or None when the object is none."""
    if feature is None or "MCPExplodedOffsets" not in feature.PropertiesList:
        return None
    return {name: FreeCAD.Vector(*value) for name, value in json.loads(feature.MCPExplodedOffsets).items()}


def _explodable(assembly):
    items = []
    for child in assembly.Group:
        if _is_component(child) and getattr(child, "LinkedObject", None) is not None:
            shape = getattr(child, "Shape", None)
            if shape is not None and not shape.isNull():
                items.append((child, shape.BoundBox.Center))
    if not items:
        raise BridgeError("empty_assembly", f"Assembly '{assembly.Name}' has no components with a shape", [_reference(assembly)])
    return items


def _reference(obj):
    return {"document": obj.Document.Name, "object": obj.Name}


def _explode_spec(mode, factor, distance, axis, offsets):
    if mode not in EXPLODE_MODES:
        raise BridgeError("invalid_arguments", f"mode must be one of {EXPLODE_MODES}")
    for label, value, low, high in (("factor", factor, 0, 10), ("distance", distance, 0, EXPLODE_MAX_OFFSET)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low < value <= high:
            raise BridgeError("invalid_arguments", f"{label} must be a finite number within ({low}, {high}]")
    spec = {"mode": mode, "factor": float(factor), "distance": float(distance), "axis": None, "offsets": None}
    if mode == "axis":
        vector = _vector(axis, "axis") if axis is not None else None
        if vector is None or vector.Length < 1e-9:
            raise BridgeError("invalid_arguments", "mode 'axis' needs a non-zero axis [x, y, z]")
        vector.normalize()
        spec["axis"] = [vector.x, vector.y, vector.z]
    elif axis is not None:
        raise BridgeError("invalid_arguments", "axis is only used with mode 'axis'")
    if mode == "manual":
        if not isinstance(offsets, dict) or not offsets:
            raise BridgeError("invalid_arguments", "mode 'manual' needs offsets {component Name: [dx, dy, dz]}")
        spec["offsets"] = {}
        for key, value in offsets.items():
            vector = _vector(value, f"offsets[{key}]")
            if vector.Length > EXPLODE_MAX_OFFSET:
                raise BridgeError("invalid_arguments", f"offsets[{key}] must not exceed {EXPLODE_MAX_OFFSET:g} mm")
            spec["offsets"][str(key)] = [vector.x, vector.y, vector.z]
    elif offsets is not None:
        raise BridgeError("invalid_arguments", "offsets are only used with mode 'manual'")
    return spec


def _explode_offsets(assembly, spec):
    items = _explodable(assembly)
    names = {child.Name for child, _ in items}
    box = FreeCAD.BoundBox()
    for child, _ in items:
        box.add(child.Shape.BoundBox)
    center = box.Center
    offsets = {child.Name: FreeCAD.Vector(0, 0, 0) for child, _ in items}
    if spec["mode"] == "radial":
        for child, point in items:
            offsets[child.Name] = (point - center) * spec["factor"]
    elif spec["mode"] == "axis":
        axis = FreeCAD.Vector(*spec["axis"])
        ranked = sorted(items, key=lambda item: (round(item[1].dot(axis), 9), item[0].Name))
        for rank, (child, _) in enumerate(ranked):
            offsets[child.Name] = axis * ((rank - (len(ranked) - 1) / 2) * spec["distance"])
    else:
        unknown = sorted(set(spec["offsets"]) - names)
        if unknown:
            raise BridgeError("invalid_reference", f"Not components of '{assembly.Name}': {unknown}", [_reference(assembly)])
        for key, value in spec["offsets"].items():
            offsets[key] = FreeCAD.Vector(*value)
    return items, offsets


def _exploded_shape(items, offsets):
    import Part

    shapes = []
    for child, _ in items:
        shape = child.Shape.copy()
        shape.translate(offsets[child.Name])
        shapes.append(shape)
    return Part.makeCompound(shapes)


def _exploded_data(feature, offsets, assembly):
    box = feature.Shape.BoundBox
    return {"reference": _reference(feature), "name": feature.Name, "assembly": _reference(assembly),
            "offsets_mm": {name: [value.x, value.y, value.z] for name, value in offsets.items()},
            "components": len(offsets), "bounding_box_mm": {"min": [box.XMin, box.YMin, box.ZMin], "max": [box.XMax, box.YMax, box.ZMax]},
            "spec": json.loads(feature.MCPExplodedSpec),
            "warnings": ["Static snapshot of the component shapes at the exploded positions; the assembly placements and joints are not changed. "
                         "Use assembly_update_exploded_view after the assembly changed."]}


_CELL_RANGE = re.compile(r"([A-Z]{1,2})([1-9][0-9]*)\Z")


def _bom_object(document, name):
    bom = _object(document, name)
    if not bom.isDerivedFrom("Assembly::BomObject"):
        raise BridgeError("invalid_arguments", f"Object '{name}' is not an Assembly::BomObject")
    return bom


def _normalize_bom_columns(columns):
    if columns is None:
        return list(DEFAULT_BOM_COLUMNS)
    if not isinstance(columns, list) or not 1 <= len(columns) <= 64:
        raise BridgeError("invalid_arguments", "columns must contain 1..64 nonempty unique strings")
    if any(not isinstance(column, str) or not column.strip() or len(column) > 128 for column in columns):
        raise BridgeError("invalid_arguments", "Each BOM column must be a nonempty string up to 128 characters")
    if len(set(columns)) != len(columns):
        raise BridgeError("invalid_arguments", "BOM column names must be unique")
    return list(columns)


def _refresh_bom(document, bom):
    """Update only this BOM from the current model (it never updates itself after edits).

    Derived data: the update runs outside the undo history, so Undo of a model edit does not revert the BOM (refresh again;
    probed on 1.1.4: undoing a refresh transaction leaves an empty BOM). Other touched objects are not recomputed.
    """
    if document.HasPendingTransaction or FreeCAD.getActiveTransaction():
        raise BridgeError("transaction_conflict", "Cannot refresh the BOM during another caller's transaction",
                          [{"document": document.Name}])
    bom.touch()
    document.recompute([bom])
    if "Invalid" in bom.State:
        raise BridgeError("recompute_failed", f"BOM '{bom.Name}' is invalid: {bom.getStatusString()}",
                          [{"document": document.Name, "object": bom.Name}])


def _cell_address(column, row):
    letters = ""
    column += 1
    while column:
        column, remainder = divmod(column - 1, 26)
        letters = chr(65 + remainder) + letters
    return f"{letters}{row}"


def _column_index(letters):
    value = 0
    for letter in letters:
        value = value * 26 + ord(letter) - 64
    return value - 1


def _cell_value(bom, address):
    try:
        value = bom.get(address)
    except Exception:
        return ""
    if isinstance(value, FreeCAD.Units.Quantity):
        return value.UserString
    if isinstance(value, bool):
        return value
    if isinstance(value, float) and math.isfinite(value) and value == int(value):
        return int(value)
    return value if isinstance(value, (str, int, float)) else str(value)


def _bom_rows(bom):
    """All cell rows of the BOM, header first; read from the native cells (exact text, no TSV quoting loss)."""
    extent = bom.getNonEmptyRange()
    if not extent:
        return []
    first, last = (_CELL_RANGE.fullmatch(part) for part in extent)
    if not first or not last:
        raise BridgeError("operation_failed", f"Unexpected BOM cell range {extent}")
    columns = _column_index(last.group(1)) + 1
    rows = int(last.group(2))
    if rows > MAX_BOM_ROWS:
        raise BridgeError("limit_exceeded", f"BOM has {rows} rows; at most {MAX_BOM_ROWS} are supported")
    return [[_cell_value(bom, _cell_address(column, row)) for column in range(columns)] for row in range(1, rows + 1)]


def _xlsx_column(index):
    name = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        name = chr(65 + rest) + name
    return name


def _xlsx_cell(reference, value):
    from xml.sax.saxutils import escape

    text = "" if value is None else str(value)
    text = "".join(ch for ch in text if ch in "\t\n\r" or ord(ch) >= 32)  # XML 1.0 forbids other control characters
    if re.fullmatch(r"-?(0|[1-9][0-9]{0,14})(\.[0-9]{1,12})?", text):
        return f'<c r="{reference}"><v>{text}</v></c>'
    return f'<c r="{reference}" t="inlineStr"><is><t xml:space="preserve">{escape(text)}</t></is></c>'  # text, never a formula


def _write_xlsx(target, rows, sheet_title="BOM"):
    """Minimal XLSX (standard library only): one sheet, numbers as numbers, everything else as inline text."""
    import zipfile
    from xml.sax.saxutils import quoteattr

    sheet_rows = []
    for row_index, row in enumerate(rows, start=1):
        cells = "".join(_xlsx_cell(f"{_xlsx_column(column)}{row_index}", value) for column, value in enumerate(row))
        sheet_rows.append(f'<row r="{row_index}">{cells}</row>')
    header = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    sheet = (header + '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
             + "".join(sheet_rows) + "</sheetData></worksheet>")
    parts = {
        "[Content_Types].xml": header + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
        "_rels/.rels": header + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": header + '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
            f'<sheet name={quoteattr(sheet_title[:31])} sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": header + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        "xl/worksheets/sheet1.xml": sheet,
    }
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in parts.items():
            archive.writestr(name, content)


# --- Procurement evaluation of a BOM (M07-M09, toolset "procurement"): rows of the BOM, no unit or currency conversion ---

def _bom_table(document, bom_name, refresh):
    bom = _bom_object(document, bom_name)
    if type(refresh) is not bool:
        raise BridgeError("invalid_arguments", "refresh must be boolean")
    if refresh:
        _refresh_bom(document, bom)
    rows = _bom_rows(bom)
    if not rows:
        raise BridgeError("empty_bom", "The BOM has no cells; create or refresh it first",
                          [{"document": document.Name, "object": bom.Name}])
    return bom, rows[0], rows[1:]


def _number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None


def _column_names(values, label, maximum=32):
    if (not isinstance(values, list) or not 1 <= len(values) <= maximum or len(set(values)) != len(values) or
            any(not isinstance(item, str) or not item.strip() or len(item) > 128 for item in values)):
        raise BridgeError("invalid_arguments", f"{label} must contain 1..{maximum} unique nonempty strings")
    return values


def _is_missing(value, markers):
    text = str(value).strip().lower()
    return text == "" or text in markers
