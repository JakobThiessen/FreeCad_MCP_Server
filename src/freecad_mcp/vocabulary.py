"""Words users bring from other CAD programs or from German -> words the tool names and descriptions use.

Only for the tool search of search mode. General CAD vocabulary, not single tool names.
"""

# Word groups that mean something else than their single words.
PHRASES = {
    "extrude cut": "pocket", "cut extrude": "pocket", "extruded cut": "pocket", "revolve cut": "groove", "bill of materials": "bom",
    "bill of material": "bom", "parts list": "bom", "flat pattern": "unfold", "zoom to fit": "fit view", "rectangular pattern": "linear pattern",
    "circular pattern": "polar pattern", "design table": "spreadsheet varset", "user parameters": "varset", "work plane": "datum",
    "construction plane": "datum", "rollback history": "undo", "finite element": "fem", "natural frequencies": "fem solve",
    "material removal": "cam check simulate", "stl to solid": "mesh to shape", "mesh to solid": "mesh to shape",
}
# Single words from other CAD programs.
FOREIGN = {
    "extrude": "extrude pad", "mate": "joint assembly", "mates": "joint assembly", "constrain": "constrain joint",
    "components": "component assembly", "shell": "thickness shell", "gusset": "rib face feature", "rib": "rib face feature",
    "emboss": "text shapestring emboss", "boolean": "boolean", "union": "fuse union", "difference": "cut", "intersect": "common",
    "toolpath": "cam operation", "gcode": "gcode cam export", "render": "screenshot capture view", "coil": "helix",
    "spring": "helix", "shaft": "shaft", "bearing": "bearing", "welle": "shaft", "wellen": "shaft", "kugellager": "bearing", "sicherungsring": "shaft", "passfeder": "shaft key", "gear": "gear", "pinion": "gear", "sprocket": "gear wheel", "pulley": "gear wheel",
    "spline": "spline gear wheel", "planetary": "gear planetary", "dimensions": "dimension properties", "hide": "visibility", "show": "visibility",
    "colour": "color", "welded": "weld frame sweep", "weld": "weld", "frame": "frame sweep", "fixed": "constraint",
    "load": "constraint", "support": "constraint", "tab": "flange", "bend": "flange bend", "workplane": "datum",
    "tabs": "dressup tabs", "hemmed": "hem", "intersection": "boolean common", "overlapping": "common", "entities": "external", "reference": "construction",
    "timeline": "tip", "appearance": "color", "red": "color", "blue": "color", "green": "color",
}
# German word stems; they are also found inside compounds ("Schnittansicht" holds "schnitt" and "ansicht").
GERMAN = {
    "zahnrad": "gear", "zahnraed": "gear", "ritzel": "gear", "zahnstange": "gear rack", "planeten": "gear planetary",
    "getriebe": "gear", "verzahnung": "gear", "kettenrad": "gear wheel sprocket", "riemenscheibe": "gear wheel pulley",
    "keilwelle": "gear wheel spline", "skizze": "sketch", "extrud": "pad extrude", "bohrung": "hole", "bohren": "hole", "senkung": "hole counterbore",
    "lochkreis": "hole pattern polar", "loch": "hole", "abrund": "fillet", "rundung": "fillet", "verrund": "fillet", "fase": "chamfer",
    "wandstaerke": "thickness", "aushoehl": "thickness shell", "hohl": "thickness shell", "baugruppe": "assembly",
    "gelenk": "joint", "bemass": "dimension", "bemassung": "dimension", "masse": "dimension", "zeichnung": "techdraw drawing",
    "stueckliste": "bom", "gewicht": "mass properties", "masseeigen": "mass properties", "berechn": "solve", "speicher": "save",
    "oeffne": "open", "export": "export", "import": "import", "rueckgaengig": "undo", "wiederhol": "redo", "spiegel": "mirror",
    "verschieb": "move placement", "dreh": "rotate", "rotationskoerper": "revolution revolve", "quader": "box", "zylinder": "cylinder",
    "kugel": "sphere", "kegel": "cone", "koerper": "body solid", "blech": "sheetmetal", "abwick": "unfold", "kollision": "collision interference",
    "pruef": "check", "fraes": "cam milling", "werkzeug": "tool", "bahn": "operation", "schraube": "screw standard",
    "mutter": "standard", "normteil": "standard", "einfueg": "add insert", "erstell": "create", "erzeug": "create", "anleg": "create",
    "zeichne": "create add", "aender": "set edit", "loesch": "delete", "datei": "document", "dokument": "document", "rippe": "rib face feature",
    "versteif": "rib face feature", "gewinde": "thread", "schnitt": "section", "ansicht": "view", "positionsnummer": "balloon",
    "netz": "mesh", "reparier": "repair", "farbe": "color", "variable": "varset", "parameter": "varset", "feder": "helix",
    "wickel": "helix", "festigkeit": "fem solve", "spannung": "fem", "wand": "bim wall", "fenster": "bim opening window",
    "tuer": "bim opening door", "dach": "bim roof", "treppe": "bim stairs", "gehaeuse": "enclosure", "deckel": "enclosure lid",
    "muster": "pattern", "linear": "linear", "kreisfoermig": "polar", "schweiss": "weld", "naht": "weld", "rahmen": "frame sweep",
    "profil": "profile", "schrift": "shapestring text", "gravur": "shapestring engrave", "gravier": "shapestring engrave",
    "text": "text", "abstand": "distance measure", "messen": "measure", "winkel": "angle", "flaeche": "surface face",
    "kante": "edge", "tasche": "pocket", "ausschnitt": "pocket cut", "vereinig": "fuse", "abzieh": "cut", "differenz": "cut",
    "ebene": "datum plane", "versatz": "offset", "material": "material", "kopier": "copy", "umbenenn": "rename",
    "sichtbar": "visibility", "ausblend": "visibility", "einblend": "visibility", "simul": "simulate", "biege": "bend flange",
    "lasche": "flange", "abkant": "flange",
    "hochzieh": "pad extrude", "ecken": "chamfer fillet edge", "brechen": "chamfer", "wuerfel": "box", "klotz": "box solid body",
    "verschmelz": "boolean fuse", "ausschneid": "boolean cut pocket", "drehen": "revolution revolve rotate", "kreis": "circle",
    "durchmesser": "diameter", "linie": "line", "gleich": "equal", "scharnier": "joint revolute assembly", "stossen": "collision interference",
    "aneinander": "collision interference", "explosion": "exploded view assembly", "drucken": "export", "ausdruck": "export",
    "vorschub": "tool controller", "haltesteg": "dressup tabs cam", "steg": "dressup tabs", "halten": "fem constraint",
    "haelt": "fem solve", "newton": "fem constraint load", "kraft": "fem constraint load", "werkstoff": "material",
    "schwer": "mass properties", "wiegt": "mass properties", "parallel": "parallel", "senkrecht": "perpendicular vertical",
    "waagrecht": "horizontal", "tangent": "tangent", "symmetr": "symmetric", "radius": "radius", "verlaenger": "extend",
    "stutz": "trim", "trimm": "trim", "teilen": "split", "skalier": "scale", "vergroesser": "scale detail",
    "rechtwinklig": "perpendicular", "festnagel": "grounded assembly", "beweglich": "joint assembly", "fuehrung": "joint slider",
    "loecher": "hole", "verteil": "pattern", "pdf": "export page", "rausgeb": "export", "ausgeben": "export", "grbl": "gcode cam export",
    "zuschnitt": "unfold", "flick": "repair", "3d-drucker": "stl export", "drucker": "stl export", "spannungen": "fem results",
    "hoehe": "extrude pad", "durchsichtig": "transparency", "transparen": "transparency", "rot ": "color", "blau": "color", "gruen": "color",
}
