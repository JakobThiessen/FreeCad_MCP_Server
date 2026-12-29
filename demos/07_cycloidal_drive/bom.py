"""Part numbers, materials and the bill of materials."""
MADE = "Fertigungsteil"
DATA = {  # part: (number, description, material or standard, source)
    "Plate": ("CD19-01", "Motorplatte", "EN AW-7075 T6", MADE), "Shaft": ("CD19-02", "Exzenterwelle", "42CrMo4 +QT", MADE),
    "Ring": ("CD19-03", "Bolzenring", "EN AW-6082 T6", MADE), "Disc": ("CD19-04", "Kurvenscheibe", "16MnCr5, 58+2 HRC", MADE),
    "Carrier": ("CD19-05", "Abtriebsflansch", "42CrMo4 +QT", MADE), "Cover": ("CD19-06", "Lagerdeckel", "EN AW-7075 T6", MADE),
    "Retainer": ("CD19-07", "Haltering", "EN AW-6082 T6", MADE), "SpacerOuter": ("CD19-08", "Distanzring aussen", "EN AW-6082 T6", MADE),
    "SpacerInner": ("CD19-09", "Distanzring innen", "EN AW-6082 T6", MADE),
    "Washer": ("CD19-10", "Anlaufscheibe", "CuSn8, Blech 0,8", MADE),
    "Bearing6804": ("6804-2RS C3", "Rillenkugellager 20x32x7", "Stahl", "Kaufteil"),
    "Bearing608": ("608-2RS C3", "Rillenkugellager 8x22x7", "Stahl", "Kaufteil"),
    "Bearing6814": ("6814-2RS", "Rillenkugellager 70x90x10", "Stahl", "Kaufteil"),
    "RingPin": ("ISO 8734 - 6 m6 x 30 - A", "Zylinderstift Gehaeuse", "Stahl gehaertet", "Kaufteil"),
    "OutPin": ("ISO 8734 - 8 m6 x 40 - A", "Zylinderstift Abtrieb", "Stahl gehaertet", "Kaufteil"),
    "Dowel": ("ISO 8734 - 5 m6 x 32 - A", "Passstift", "Stahl gehaertet", "Kaufteil"),
    "ScrewM5x55": ("ISO 4762 - M5x55", "Zylinderschraube Gehaeuse", "8.8", "Kaufteil"),
    "ScrewM5x12": ("ISO 4762 - M5x12", "Zylinderschraube Motor", "8.8", "Kaufteil"),
    "ScrewM4x12": ("ISO 10642 - M4x12", "Senkschraube Haltering", "8.8", "Kaufteil"),
    "SetScrewM4x4": ("ISO 4026 - M4x4", "Gewindestift Welle", "Klasse 45H", "Kaufteil"),
    "Circlip": ("DIN 471 - 70x2,5", "Sicherungsring", "Federstahl", "Kaufteil"),
    "Motor": ("NEMA 23, 1,9 Nm, Welle 8 x 21 mm", "Schrittmotor", "", "Kaufteil"),
}


async def describe(cad, doc, bodies):
    """Write number, description and material to every part (columns of the bill of materials)."""
    for body in bodies.values():
        await cad("add_properties", doc_name=doc, obj_name=body, preset="procurement")
    await cad("set_properties_bulk", doc_name=doc, items=[
        {"obj_name": body, "values": dict(zip(("PartNumber", "Description", "Material", "Supplier"), DATA[part]))}
        for part, body in bodies.items()])


async def create(cad, doc, assembly, csv_path):
    name = (await cad("assembly_create_bom", doc_name=doc, name="PartsList", assembly_name=assembly,
                      columns=["Index", "Name", "Quantity", ".PartNumber", ".Description", ".Material", ".Supplier"]))["name"]
    await cad("assembly_export_bom", doc_name=doc, bom_name=name, path=csv_path, format="csv", delimiter="semicolon", refresh=True)
    return name
