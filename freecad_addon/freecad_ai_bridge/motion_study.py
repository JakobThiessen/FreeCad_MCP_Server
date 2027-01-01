"""Extras of the assembly motion check: solver-driven linkages, smallest clearance and traced points.

With motion.solver the driven components are held by temporary ground joints at each pose, so that FreeCAD's Assembly solver
places the rest of the mechanism. The solver can report success while joints are left open, therefore every joint is measured.
"""

import math

import FreeCAD

from freecad_ai_bridge.assembly_ops import (COUPLING_JOINTS, _collision_pairs, _component, _is_component, _joint_group,
                                            _load_joint_module, _reference_data, _require_satisfied, _vector)
from freecad_ai_bridge.contracts import BridgeError, exact_bounds

LENGTH_TOLERANCE = 0.001     # mm
ANGLE_TOLERANCE = 0.01       # degrees
DEGREES_PER_SOLVE = 10.0     # smaller increments keep the solver on the same branch of a linkage
SOLVES_PER_MOVE = 4          # at least this many increments per step of a straight move
MAX_TRACES = 8
_VERIFIED = ("Fixed", "Revolute", "Cylindrical", "Slider", "Ball", "Parallel", "Distance", "Angle")


def _kind(joint):
    return joint.JointType.lower().replace("rackpinion", "rack_pinion")


def _ends(joint):
    return [(_reference_data(reference) or {}).get("component") for reference in (joint.Reference1, joint.Reference2)]


def _frames(joint):
    import UtilsAssembly

    return (UtilsAssembly.getJcsGlobalPlc(joint.Placement1, joint.Reference1),
            UtilsAssembly.getJcsGlobalPlc(joint.Placement2, joint.Reference2))


def _turned(first, second):
    """Angle in degrees between two rotations."""
    angle = math.degrees(first.inverted().multiply(second).Angle) % 360.0
    return min(angle, 360.0 - angle)


def left_open(assembly):
    """Hinges and ball joints that the present pose does not satisfy; the solver can report success all the same."""
    study = object.__new__(Study)
    study.assembly, study._twists = assembly, {}
    return [text for text in (study._open(joint) for joint in _joint_group(assembly).Group
                              if getattr(joint, "JointType", None) in ("Revolute", "Cylindrical", "Ball")
                              and not joint.Suppressed and joint.Reference1 is not None and joint.Reference2 is not None) if text]


class Study:
    def __init__(self, assembly, motion, drives, steps):
        """drives: the given and the coupled drive dicts of the motion check."""
        self.assembly, self.drives, self.steps = assembly, drives, steps
        self.solver = self._flag(motion, "solver")
        self.clearance = self._flag(motion, "clearance")
        group = _joint_group(assembly)
        self.joints = [item for item in group.Group if hasattr(item, "JointType") and not item.Suppressed
                       and item.Reference1 is not None and item.Reference2 is not None]
        self.grounded = {item.ObjectToGround.Name for item in group.Group
                         if hasattr(item, "ObjectToGround") and item.ObjectToGround is not None}
        self.traces = self._traces(motion.get("trace"))
        self.smallest = None
        self.failure = None
        self.warnings = []
        self._holds, self._suppressed, self._twists = [], [], {}
        self.increments = 1
        self.moving = {drive["component"].Name for drive in drives}
        if self.solver:
            self._prepare_solver()

    @staticmethod
    def _flag(motion, key):
        value = motion.get(key, False)
        if type(value) is not bool:
            raise BridgeError("invalid_arguments", f"motion.{key} must be boolean")
        return value

    def _traces(self, items):
        if items is None:
            return []
        if not isinstance(items, list) or not 1 <= len(items) <= MAX_TRACES:
            raise BridgeError("invalid_arguments", f"motion.trace takes 1..{MAX_TRACES} entries with component and point")
        traces = []
        for item in items:
            if not isinstance(item, dict) or set(item) != {"component", "point"}:
                raise BridgeError("invalid_arguments", "every motion.trace entry takes component and point")
            component = _component(self.assembly, item["component"])
            traces.append((component, _vector(item["point"], "motion.trace.point"), []))
        return traces

    def _prepare_solver(self):
        held = [drive["component"].Name for drive in self.drives]
        fixed = sorted(set(held) & self.grounded)
        if fixed:
            raise BridgeError("invalid_arguments", f"A grounded component cannot be driven: {', '.join(fixed)}")
        turn = max(abs(drive["angle"]) for drive in self.drives) / self.steps
        moves = any(drive["move"].Length > 1e-9 for drive in self.drives)
        self.increments = max(1, math.ceil(turn / DEGREES_PER_SOLVE), SOLVES_PER_MOVE if moves else 1)
        # everything that hangs on a driven part through joints may move
        pending = list(held)
        while pending:
            name = pending.pop()
            for joint in self.joints:
                ends = _ends(joint)
                if name in ends and _kind(joint) not in COUPLING_JOINTS:
                    for other in ends:
                        if other and other not in self.moving and other not in self.grounded:
                            self.moving.add(other)
                            pending.append(other)
        for joint in self.joints:
            if _kind(joint) in COUPLING_JOINTS and not all(end in held or end in self.grounded for end in _ends(joint)) \
                    and any(end in self.moving for end in _ends(joint)):
                self.warnings.append(f"{joint.Label}: this coupling is only followed from a drive; a part behind it that the "
                                     "solver moves does not carry its partner along")
        unverified = sorted({joint.Label for joint in self.joints
                             if _kind(joint) not in COUPLING_JOINTS and joint.JointType not in _VERIFIED})
        if unverified:
            self.warnings.append(f"Joints that could not be measured: {', '.join(unverified)}")

    # --- solver ---

    def __enter__(self):
        if not self.solver:
            return self
        module = _load_joint_module()
        for joint in self.joints:   # couplings are applied by the drives; the solver must not fight them
            if _kind(joint) in COUPLING_JOINTS:
                joint.Suppressed = True
                self._suppressed.append(joint)
        self.joints = [joint for joint in self.joints if joint not in self._suppressed]
        group = _joint_group(self.assembly)
        for drive in self.drives:
            hold = group.newObject("App::FeaturePython", "MotionHold")
            module.GroundedJoint(hold, drive["component"])
            if FreeCAD.GuiUp:
                module.ViewProviderGroundedJoint(hold.ViewObject)
            self._holds.append(hold.Name)
        return self

    def __exit__(self, *_error):
        """Removes the holds and re-activates the couplings; the caller restores the placements afterwards."""
        for name in self._holds:
            self.assembly.Document.removeObject(name)
        for joint in self._suppressed:
            joint.Suppressed = False
        self._holds, self._suppressed = [], []
        return False

    def solve(self, wanted):
        """Put the driven parts at wanted ({component Name: Placement}) and solve; the reason of a failure or None."""
        document = self.assembly.Document
        for name, placement in wanted.items():
            document.getObject(name).Placement = placement
        document.recompute()
        try:
            code = int(self.assembly.solve(True))
        except Exception as error:
            return f"the solver raised an error: {error}"
        if code != 0:
            return f"the solver returned code {code}"
        for name, placement in wanted.items():
            got = document.getObject(name).Placement
            if (got.Base - placement.Base).Length > LENGTH_TOLERANCE or _turned(got.Rotation, placement.Rotation) > ANGLE_TOLERANCE:
                return f"the mechanism cannot reach this position: the solver pushed the driven '{name}' away"
        open_joints = [text for text in (self._open(joint) for joint in self.joints) if text]
        return "joints are left open: " + "; ".join(open_joints[:4]) if open_joints else None

    def _open(self, joint):
        """Text about a joint that the current pose does not satisfy, else None."""
        kind = joint.JointType
        if kind in ("Distance", "Parallel", "Angle"):
            try:
                _require_satisfied(self.assembly, joint, joint.Angle.Value if kind == "Angle" else None)
            except BridgeError:
                return f"{joint.Label} ({kind})"
            return None
        if kind not in _VERIFIED:
            return None
        first, second = _frames(joint)
        delta = second.Base - first.Base
        axis, other = (frame.Rotation.multVec(FreeCAD.Vector(0, 0, 1)) for frame in (first, second))
        gap = (delta.cross(axis) if kind in ("Cylindrical", "Slider") else delta).Length
        tilt = 0.0
        if kind != "Ball":
            tilt = math.degrees(axis.getAngle(other))
            tilt = min(tilt, 180.0 - tilt)
        if kind in ("Fixed", "Slider"):     # no turning about the axis either: compare with the start
            relative = first.Rotation.inverted().multiply(second.Rotation)
            start = self._twists.setdefault(joint.Name, relative)
            tilt = max(tilt, _turned(start, relative))
        if gap <= LENGTH_TOLERANCE and tilt <= ANGLE_TOLERANCE:
            return None
        return f"{joint.Label} ({kind}, off by {gap:.4g} mm / {tilt:.4g} deg)"

    # --- results of a step ---

    def record(self, index):
        outer = self.assembly.getGlobalPlacement()
        for component, point, path in self.traces:
            position = outer.multiply(component.Placement).multVec(point)
            path.append([round(value, 4) for value in position])
        if self.clearance:
            self._measure(index)

    def _measure(self, index):
        """Smallest distance between parts of which one moves; parts joined by a joint touch by design and are left out."""
        components = [item for item in self.assembly.Group if _is_component(item)]
        joined = {frozenset(_ends(joint)) for joint in _joint_group(self.assembly).Group
                  if hasattr(joint, "JointType") and joint.Reference1 is not None and joint.Reference2 is not None}
        shapes = [(item.Name, item.Shape, exact_bounds(item.Shape)) for item in components]
        candidates = []
        for number, (first, shape, box) in enumerate(shapes):
            for second, other, other_box in shapes[number + 1:]:
                if not (first in self.moving or second in self.moving) or frozenset((first, second)) in joined:
                    continue
                gap = math.sqrt(sum(max(low1 - high2, low2 - high1, 0.0) ** 2 for low1, high1, low2, high2 in (
                    (box.XMin, box.XMax, other_box.XMin, other_box.XMax), (box.YMin, box.YMax, other_box.YMin, other_box.YMax),
                    (box.ZMin, box.ZMax, other_box.ZMin, other_box.ZMax))))
                candidates.append((gap, first, second, shape, other))
        for gap, first, second, shape, other in sorted(candidates, key=lambda item: item[0]):
            if self.smallest is not None and gap >= self.smallest["distance_mm"]:
                break
            distance = float(shape.distToShape(other)[0])
            if distance <= LENGTH_TOLERANCE and shape.common(other).Volume > 0:
                distance = 0.0
            if self.smallest is None or distance < self.smallest["distance_mm"]:
                self.smallest = {"distance_mm": round(distance, 4), "first": first, "second": second,
                                 "step": index, "fraction": index / self.steps}

    def result(self):
        data = {}
        if self.solver:
            data["solver"] = True
            if self.failure:
                data["solver_failure"] = self.failure
        if self.clearance:
            data["smallest_clearance"] = self.smallest
        if self.traces:
            data["traces"] = [{"component": component.Name, "point": list(point), "path": path}
                              for component, point, path in self.traces]
        return data
