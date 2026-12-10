"""
Sample IFC file with real geometry (Faza 17): a 5-storey frame building, every element a true 3D shape.

  python samples/generate_geometry_ifc.py   ->  samples/geometriya_bino.ifc

The older samples (namuna_bino.ifc, navroz_majmuasi.ifc) name their elements but give them no shape
(Representation = $), so a 3D viewer has nothing to draw. Here each slab, wall, column and beam is a rectangle
extruded upward (IfcExtrudedAreaSolid), placed on its storey (IfcLocalPlacement). Schema IFC4, metres.

Building: 24 m x 14 m, 5 storeys of 3.2 m; per storey a floor slab, 4 outer walls, 1 inner wall,
a 4 x 3 column grid and 4 beams.

Faza 19 (inspector): after the geometry, the file also carries the data an engineer looks at, written at the end
so every earlier #id (the storeys' step ids among them) stays the same:
- area and volume units (m², m³) next to the metre, for the quantities;
- materials (IfcRelAssociatesMaterial): concrete for slabs, columns and beams, brick for walls;
- property sets: Pset_WallCommon (IsExternal true for the 4 outer walls, false for the inner one, LoadBearing),
  Pset_ColumnCommon and Pset_SlabCommon (LoadBearing);
- base quantities (IfcElementQuantity) of every wall, column and slab: lengths, column cross-section, net volume.
Beams get a material but no property set and no quantities, on purpose: a viewer must show "not available" there.
"""
from pathlib import Path

OUT = Path(__file__).with_name("geometriya_bino.ifc")
STOREYS, STOREY_HEIGHT = 5, 3.2
LENGTH, WIDTH = 24.0, 14.0
SLAB, WALL_T, COLUMN, BEAM_H = 0.25, 0.3, 0.45, 0.5
GUID_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"

lines, counter = [], [0]
parts_data = []   # (ref, kind, length, width, height, outer wall?) of every element, for the data written at the end


def e(text: str) -> str:
    """Write one entity, return its reference (#n)."""
    counter[0] += 1
    lines.append(f"#{counter[0]}={text};")
    return f"#{counter[0]}"


def guid() -> str:
    """A deterministic 22-character IFC GlobalId, so the file is the same on every run."""
    n, chars = counter[0] + 1, []
    for _ in range(22):
        n, r = divmod(n, 64)
        chars.append(GUID_CHARS[r])
    return "'3Geo" + "".join(chars)[:18] + "'"


def num(value: float) -> str:
    text = f"{value:.4f}".rstrip("0")
    return text + "0" if text.endswith(".") else text


def point(*xyz) -> str:
    return e(f"IFCCARTESIANPOINT(({','.join(num(v) for v in xyz)}))")


def axis3d(x=0.0, y=0.0, z=0.0) -> str:
    return e(f"IFCAXIS2PLACEMENT3D({point(x, y, z)},$,$)")


def placement(relative_to, x=0.0, y=0.0, z=0.0) -> str:
    # STEP allows an entity only by reference (#n), never written inline inside another one
    return e(f"IFCLOCALPLACEMENT({relative_to or '$'},{axis3d(x, y, z)})")


def box_shape(context, length, width, height, cx, cy) -> str:
    """A length x width rectangle centred at (cx, cy) in the element's placement, extruded `height` upward."""
    centre = e(f"IFCAXIS2PLACEMENT2D({e(f'IFCCARTESIANPOINT(({num(cx)},{num(cy)}))')},$)")
    profile = e(f"IFCRECTANGLEPROFILEDEF(.AREA.,$,{centre},{num(length)},{num(width)})")
    solid = e(f"IFCEXTRUDEDAREASOLID({profile},{axis3d()},{UP[0]},{num(height)})")
    body = e(f"IFCSHAPEREPRESENTATION({context},'Body','SweptSolid',({solid}))")
    return e(f"IFCPRODUCTDEFINITIONSHAPE($,$,({body}))")


def element(kind, name, storey_place, context, x, y, z, length, width, height, predefined=".NOTDEFINED.",
            outer=False) -> str:
    """IfcSlab / IfcWall / IfcColumn / IfcBeam (IFC4: 9 attributes, the last is PredefinedType)."""
    place = placement(storey_place, x, y, z)
    shape = box_shape(context, length, width, height, 0.0, 0.0)
    text = name.replace("'", "''")   # STEP strings double a quote, else "To'sin" would end the string early
    ref = e(f"{kind}({guid()},$,'{text}',$,$,{place},{shape},$,{predefined})")
    parts_data.append((ref, kind, length, width, height, outer))
    return ref


def objects(refs) -> str:
    return "(" + ",".join(refs) + ")"


def property_set(name, values, refs) -> None:
    """One IfcPropertySet of boolean single values, shared by every element in refs."""
    props = [e(f"IFCPROPERTYSINGLEVALUE('{key}',$,IFCBOOLEAN({'.T.' if value else '.F.'}),$)")
             for key, value in values.items()]
    pset = e(f"IFCPROPERTYSET({guid()},$,'{name}',$,{objects(props)})")
    e(f"IFCRELDEFINESBYPROPERTIES({guid()},$,$,$,{objects(refs)},{pset})")


QTO = {"IFCWALL": "Qto_WallBaseQuantities", "IFCCOLUMN": "Qto_ColumnBaseQuantities", "IFCSLAB": "Qto_SlabBaseQuantities"}


def quantities(kind, length, width, height, refs) -> None:
    """Base quantities as the IFC4 Qto_*BaseQuantities name them (IfcQuantityLength / Area / Volume:
    Name, Description, Unit, Value, Formula). A wall's Length runs along it and Width is its thickness;
    a column's Length is its height."""
    if kind == "IFCCOLUMN":
        values = [("LENGTH", "Length", height), ("AREA", "CrossSectionArea", length * width)]
    elif kind == "IFCWALL":
        values = [("LENGTH", "Length", max(length, width)), ("LENGTH", "Width", min(length, width)),
                  ("LENGTH", "Height", height)]
    else:
        values = [("LENGTH", "Length", length), ("LENGTH", "Width", width), ("LENGTH", "Depth", height)]
    values.append(("VOLUME", "NetVolume", length * width * height))
    refs_q = [e(f"IFCQUANTITY{measure}('{name}',$,$,{num(value)},$)") for measure, name, value in values]
    qto = e(f"IFCELEMENTQUANTITY({guid()},$,'{QTO[kind]}',$,$,{objects(refs_q)})")
    e(f"IFCRELDEFINESBYPROPERTIES({guid()},$,$,$,{objects(refs)},{qto})")


def element_data() -> None:
    """Materials, property sets and quantities of the elements drawn above (see the module docstring)."""
    area = e("IFCSIUNIT(*,.AREAUNIT.,$,.SQUARE_METRE.)")
    volume = e("IFCSIUNIT(*,.VOLUMEUNIT.,$,.CUBIC_METRE.)")
    lines[:] = [line.replace("@AREA", area).replace("@VOLUME", volume) for line in lines]
    concrete = e("IFCMATERIAL('Beton B25',$,'Beton')")
    brick = e("IFCMATERIAL('G''isht M100',$,'G''isht')")
    walls = [p[0] for p in parts_data if p[1] == "IFCWALL"]
    e(f"IFCRELASSOCIATESMATERIAL({guid()},$,$,$,{objects(walls)},{brick})")
    e(f"IFCRELASSOCIATESMATERIAL({guid()},$,$,$,{objects(p[0] for p in parts_data if p[1] != 'IFCWALL')},{concrete})")
    property_set("Pset_WallCommon", {"IsExternal": True, "LoadBearing": True}, [p[0] for p in parts_data if p[5]])
    property_set("Pset_WallCommon", {"IsExternal": False, "LoadBearing": False},
                 [p[0] for p in parts_data if p[1] == "IFCWALL" and not p[5]])
    property_set("Pset_ColumnCommon", {"LoadBearing": True}, [p[0] for p in parts_data if p[1] == "IFCCOLUMN"])
    property_set("Pset_SlabCommon", {"LoadBearing": True}, [p[0] for p in parts_data if p[1] == "IFCSLAB"])
    same_size = {}                                    # elements of one size share one quantity set
    for ref, kind, length, width, height, _ in parts_data:
        if kind in QTO:
            same_size.setdefault((kind, length, width, height), []).append(ref)
    for (kind, length, width, height), refs in same_size.items():
        quantities(kind, length, width, height, refs)


UP = [None]   # the shared "+Z" direction, written once at the start of the data section


def build() -> str:
    UP[0] = e("IFCDIRECTION((0.,0.,1.))")
    unit = e("IFCSIUNIT(*,.LENGTHUNIT.,$,.METRE.)")
    # the area and volume units are written at the end (element_data) so no earlier #id moves; STEP allows a
    # reference to a later entity
    units = e(f"IFCUNITASSIGNMENT(({unit},@AREA,@VOLUME))")
    world = axis3d()
    model_ctx = e(f"IFCGEOMETRICREPRESENTATIONCONTEXT($,'Model',3,1.E-05,{world},$)")
    body_ctx = e(f"IFCGEOMETRICREPRESENTATIONSUBCONTEXT('Body','Model',*,*,*,*,{model_ctx},$,.MODEL_VIEW.,$)")
    project = e(f"IFCPROJECT({guid()},$,'Geometriya namunasi',$,$,$,$,({model_ctx}),{units})")
    site_place = placement(None)
    site = e(f"IFCSITE({guid()},$,'Uchastka',$,$,{site_place},$,$,.ELEMENT.,$,$,$,$,$)")
    building_place = placement(site_place)
    building = e(f"IFCBUILDING({guid()},$,'Blok G',$,$,{building_place},$,$,.ELEMENT.,$,$,$)")
    e(f"IFCRELAGGREGATES({guid()},$,$,$,{project},({site}))")
    e(f"IFCRELAGGREGATES({guid()},$,$,$,{site},({building}))")

    storeys = []
    for level in range(STOREYS):
        elevation = level * STOREY_HEIGHT
        place = placement(building_place, 0, 0, elevation)
        storey = e(f"IFCBUILDINGSTOREY({guid()},$,'{level + 1}-qavat',$,$,{place},$,$,.ELEMENT.,{num(elevation)})")
        storeys.append(storey)
        wall_h = STOREY_HEIGHT - SLAB
        cx, cy = LENGTH / 2, WIDTH / 2
        parts = [
            element("IFCSLAB", f"Plita P-{level + 1}", place, body_ctx, cx, cy, 0, LENGTH, WIDTH, SLAB, ".FLOOR."),
            element("IFCWALL", f"Devor D-{level + 1}.1", place, body_ctx, cx, WALL_T / 2, SLAB, LENGTH, WALL_T, wall_h, outer=True),
            element("IFCWALL", f"Devor D-{level + 1}.2", place, body_ctx, cx, WIDTH - WALL_T / 2, SLAB, LENGTH, WALL_T, wall_h, outer=True),
            element("IFCWALL", f"Devor D-{level + 1}.3", place, body_ctx, WALL_T / 2, cy, SLAB, WALL_T, WIDTH, wall_h, outer=True),
            element("IFCWALL", f"Devor D-{level + 1}.4", place, body_ctx, LENGTH - WALL_T / 2, cy, SLAB, WALL_T, WIDTH, wall_h, outer=True),
            element("IFCWALL", f"Ichki devor D-{level + 1}.5", place, body_ctx, cx, cy, SLAB, WALL_T, WIDTH - 2 * WALL_T, wall_h),
        ]
        number = 0
        for x in (2.0, 9.0, 15.0, 22.0):
            for y in (2.0, 7.0, 12.0):
                number += 1
                parts.append(element("IFCCOLUMN", f"Ustun K-{level + 1}.{number}", place, body_ctx, x, y, SLAB,
                                     COLUMN, COLUMN, wall_h - BEAM_H, ".COLUMN."))
        for index, y in enumerate((2.0, 12.0), start=1):
            parts.append(element("IFCBEAM", f"To'sin B-{level + 1}.{index}", place, body_ctx, cx, y,
                                 STOREY_HEIGHT - BEAM_H, LENGTH - 3.0, COLUMN, BEAM_H, ".BEAM."))
        for index, x in enumerate((2.0, 22.0), start=3):
            parts.append(element("IFCBEAM", f"To'sin B-{level + 1}.{index}", place, body_ctx, x, cy,
                                 STOREY_HEIGHT - BEAM_H, COLUMN, WIDTH - 3.0, BEAM_H, ".BEAM."))
        e(f"IFCRELCONTAINEDINSPATIALSTRUCTURE({guid()},$,$,$,({','.join(parts)}),{storey})")
    e(f"IFCRELAGGREGATES({guid()},$,$,$,{building},({','.join(storeys)}))")
    element_data()

    header = ("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('ViewDefinition [ReferenceView]'),'2;1');\n"
              "FILE_NAME('geometriya_bino.ifc','2026-12-10T00:00:00',('ARIN'),('ARIN Construction'),'',"
              "'ARIN sample generator','');\nFILE_SCHEMA(('IFC4'));\nENDSEC;\nDATA;\n")
    return header + "\n".join(lines) + "\nENDSEC;\nEND-ISO-10303-21;\n"


if __name__ == "__main__":
    OUT.write_text(build(), encoding="ascii")
    print(f"{OUT.name}: {counter[0]} entities")
