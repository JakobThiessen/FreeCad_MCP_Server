"""Versioned metadata and errors for structured bridge operations."""

CONTRACT_VERSION = "2.0"
BRIDGE_API_VERSION = "1.0.0"


class BridgeError(ValueError):
    """Expected failure with a stable code and explicit affected references."""

    def __init__(self, code, message, references=None, diagnostics=None):
        super().__init__(message)
        self.code = code
        self.references = references or []
        self.diagnostics = diagnostics


def error_response(error):
    """Keep the legacy error string alongside structured failure metadata."""
    if isinstance(error, BridgeError):
        code = error.code
    elif isinstance(error, TimeoutError):
        code = "execution_timeout"
    elif isinstance(error, (ValueError, TypeError)):
        code = "invalid_arguments"
    else:
        code = "operation_failed"
    response = {
        "error": str(error),
        "error_details": {
            "code": code,
            "message": str(error),
            "cause": type(error).__name__,
            "references": getattr(error, "references", []),
            "retryable": False,
            "state": getattr(error, "bridge_state", "unchanged" if isinstance(error, BridgeError) else "unknown"),
            "rollback_error": getattr(error, "rollback_error", None),
        },
    }
    if getattr(error, "diagnostics", None) is not None:
        response["error_details"]["diagnostics"] = error.diagnostics
    return response


def exact_bounds(shape):
    """Bounding box of the exact geometry; shape.BoundBox follows the display triangulation of curved faces."""
    try:
        return shape.optimalBoundingBox(False, False)
    except (AttributeError, TypeError, RuntimeError):
        return shape.BoundBox


def has_shape(obj):
    """True for a non-empty CAD shape. The ``Shape`` property of FEM Gmsh meshes (and of some FEM results in 26.3) is
    something else, usually a link to another object, and has no ``isNull``."""
    shape = getattr(obj, "Shape", None)
    return bool(shape) and hasattr(shape, "isNull") and not shape.isNull()
