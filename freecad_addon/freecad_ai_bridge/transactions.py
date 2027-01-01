"""Owned document transactions; files and document lifecycle are excluded."""

import sys
from contextlib import contextmanager

from freecad_ai_bridge.contracts import BridgeError

_DRAFT_WIRE_TOLERANCE = 1e-7


def draft_wire_snapshot(doc):
    """Placement/Start/End of native Draft wires/lines before undo, redo or abort restores their properties."""
    import FreeCAD

    return {obj.Name: (FreeCAD.Placement(obj.Placement), FreeCAD.Vector(obj.Start), FreeCAD.Vector(obj.End))
            for obj in doc.Objects
            if type(getattr(obj, "Proxy", None)).__module__ == "draftobjects.wire"
            and {"Points", "Start", "End"} <= set(obj.PropertiesList)}


@contextmanager
def draft_wire_restore_guard(doc):
    """Keep native Draft wires from reacting to property restoration during undo or redo (no open transaction).

    Draft Wire.onChanged rewrites Points from Start/End/Length with whatever Placement is current, and
    undo restores properties in unspecified order, so the result can drift (rigidly shifted points).
    While the guard is active only the change bookkeeping of onChanged runs; every stored value is then
    restored verbatim and stays mutually consistent.
    """
    swapped = []
    for obj in doc.Objects:
        proxy = getattr(obj, "Proxy", None)
        if (type(proxy).__module__ == "draftobjects.wire" and hasattr(proxy, "props_changed_store")
                and {"Points", "Start", "End"} <= set(obj.PropertiesList)):
            swapped.append((obj, proxy))
    for obj, proxy in swapped:
        obj.Proxy = _BookkeepingOnlyProxy(proxy)
    try:
        yield
    finally:
        for obj, proxy in swapped:
            try:
                obj.Proxy = proxy
            except Exception:
                pass


class _BookkeepingOnlyProxy:
    """Delegates to a Draft wire proxy but reduces onChanged to its change bookkeeping."""

    def __init__(self, proxy):
        object.__setattr__(self, "_proxy", proxy)

    def __getattr__(self, name):
        return getattr(object.__getattribute__(self, "_proxy"), name)

    def onChanged(self, obj, prop):
        object.__getattribute__(self, "_proxy").props_changed_store(prop)


def repair_draft_wire_endpoints(doc, placements):
    """Undo native Draft endpoint drift caused by unordered property restoration.

    Draft Wire.onChanged rewrites Points[0]/Points[-1] from the global Start/End using the Placement
    current at that moment. Undo/redo/abort restore properties in unspecified order, so an endpoint can
    be computed with the pre-restore Placement. Only that exact signature is repaired: Placement and the
    endpoint changed during the restore and the point equals the pre-restore Placement inverse. Returns Names.
    """
    import FreeCAD

    repaired = []
    for name, (before, start_before, end_before) in placements.items():
        obj = doc.getObject(name)
        if obj is None or not {"Points", "Start", "End"} <= set(obj.PropertiesList) or len(obj.Points) < 2:
            continue
        after = FreeCAD.Placement(obj.Placement)
        if after.isSame(before, _DRAFT_WIRE_TOLERANCE):
            continue
        points = list(obj.Points)
        changed = False
        for index, endpoint, previous in ((0, obj.Start, start_before), (-1, obj.End, end_before)):
            if endpoint.isEqual(previous, _DRAFT_WIRE_TOLERANCE):
                continue
            expected = after.inverse().multVec(endpoint)
            if (points[index].isEqual(before.inverse().multVec(endpoint), _DRAFT_WIRE_TOLERANCE)
                    and not points[index].isEqual(expected, _DRAFT_WIRE_TOLERANCE)):
                points[index] = expected
                changed = True
        if changed:
            obj.Points = points
            repaired.append(name)
    return repaired


def object_identities(doc):
    return {(obj.Name, obj.ID) for obj in doc.Objects}


def rebind_restored_expressions(doc, before):
    """Reconnect expressions of objects that undo, redo or abort has just re-created.

    FreeCAD restores such an object with its expressions, but changes of the referenced variables no longer reach it until the
    expression is set again (docs/BATCH_MODELING.md). Existing objects that refer to a re-created one are treated the same way.
    Undo and redo records are not affected. ``before``: object_identities() before the restore. Returns the affected Names.
    """
    restored = {name for name, _ in object_identities(doc) - before}
    if not restored:
        return []
    rebound = []
    for obj in doc.Objects:
        engine = list(getattr(obj, "ExpressionEngine", None) or ())
        if not engine or (obj.Name not in restored and not any(item.Name in restored for item in obj.OutList)):
            continue
        for path, *expression in engine:
            obj.setExpression(path, None)
            obj.setExpression(path, *expression)
        rebound.append(obj.Name)
    return rebound


@contextmanager
def document_transaction(doc, label, owned=False, recompute=True):
    if owned:
        yield
        return
    import FreeCAD

    if doc.HasPendingTransaction or FreeCAD.getActiveTransaction():
        raise BridgeError("transaction_conflict", "Document has an open transaction owned by another caller",
                          [{"document": doc.Name}])
    visibility = {obj.Name: obj.ViewObject.Visibility for obj in doc.Objects if obj.ViewObject}
    looks = face_looks = None
    if getattr(FreeCAD, "GuiUp", False):
        from freecad_ai_bridge import face_colors, view_ops

        looks = view_ops._body_tips(doc)
        face_looks = face_colors.snapshot(doc)
    # selections can only exist once geometry_ops is loaded
    revisions = getattr(sys.modules.get("freecad_ai_bridge.geometry_ops"), "_revisions", None)
    if revisions:
        revisions.token(doc)
        revision = list(revisions.documents[doc.Name])
    from freecad_ai_bridge import lettering_guard

    letterings = lettering_guard.snapshot(doc) if recompute else {}
    doc.UndoMode = 1
    doc.openTransaction(label)
    application_transaction = FreeCAD.getActiveTransaction()
    before = object_identities(doc) if revisions else None
    # an untouched document: else the rollback recompute changes geometry
    clean = revisions and not any("Touched" in obj.State for obj in doc.Objects)

    def close_application_transaction(abort):
        if application_transaction and FreeCAD.getActiveTransaction() == application_transaction:
            FreeCAD.closeActiveTransaction(abort, application_transaction[1])

    try:
        yield
        if recompute:
            doc.recompute()
            lettering_guard.verify(doc, letterings)
        if looks is not None:
            view_ops._carry_body_looks(doc, looks)
        if face_looks is not None:
            face_colors.restore(doc, face_looks)
        doc.commitTransaction()
        close_application_transaction(False)
    except Exception as error:
        try:
            for name, visible in visibility.items():
                obj = doc.getObject(name)
                if obj and obj.ViewObject and obj.ViewObject.Visibility != visible:
                    obj.ViewObject.Visibility = visible
            placements = draft_wire_snapshot(doc)
            identities = object_identities(doc)
            doc.abortTransaction()
            close_application_transaction(True)
            rebound = rebind_restored_expressions(doc, identities)
            repaired = repair_draft_wire_endpoints(doc, placements)
            doc.recompute()
            if doc.HasPendingTransaction:
                doc.abortTransaction()
            if clean and not rebound and not repaired and object_identities(doc) == before:
                # nothing is different, so face and edge selections made before the refused call stay valid
                revisions.documents[doc.Name] = revision
            error.bridge_state = "rolled_back"
        except Exception as rollback_error:
            error.bridge_state = "unknown"
            error.rollback_error = str(rollback_error)
        raise
