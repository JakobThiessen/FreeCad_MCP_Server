"""Script for freecadcmd (used by ``freecad-mcp headless``): start the bridge without a GUI."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from freecad_ai_bridge import headless  # noqa: E402

headless.run()
os._exit(0)
