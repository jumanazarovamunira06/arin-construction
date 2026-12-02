"""management.ifc (9.3): IFC file -> buildings -> storeys (by elevation) -> element counts. Pure, no database."""
import re
import time
from pathlib import Path

import pytest

from management.ifc import BROKEN, IfcError, read_ifc

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


def sample(name: str):
    return read_ifc((SAMPLES / name).read_bytes())


def file_count(name: str, *types: str) -> int:
    """How many entities of these types the sample file holds — counted independently of the reader."""
    text = (SAMPLES / name).read_text("latin-1")
    return sum(len(re.findall(rf"^#\d+\s*=\s*{t}\(", text, re.M)) for t in types)


def total(building, category: str) -> int:
    return sum(storey.elements.get(category, 0) for storey in building.storeys)


def ifc(data: str, schema: str = "IFC4") -> bytes:
    return ("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('ViewDefinition'),'2;1');\n"
            "FILE_NAME('t.ifc','2026-12-02T10:00:00',('A'),('B'),'','X','');\n"
            f"FILE_SCHEMA(('{schema}'));\nENDSEC;\nDATA;\n{data}\nENDSEC;\nEND-ISO-10303-21;\n").encode("latin-1")


def storey(entity_id: int, name: str = "'Q'", elevation: str = "0.", long_name: str = "$") -> str:
    return f"#{entity_id}=IFCBUILDINGSTOREY('S{entity_id}',$,{name},$,$,$,$,{long_name},.ELEMENT.,{elevation});"


# --- the two sample models ------------------------------------------------------------------------

def test_single_building_sample_whose_storeys_are_not_linked_to_the_building():
    model = sample("namuna_bino.ifc")
    assert model.schema == "IFC2X3"
    [building] = model.buildings
    assert (building.key, building.name) == ("3Arin0Building00000001", "Blok A")
    assert [s.name for s in building.storeys][:2] == ["1-qavat: avtoturargoh", "2-qavat: tijorat"]
    assert building.storeys[-1].name == "9-qavat: penthaus"
    assert [s.elevation for s in building.storeys] == [0.0, 3.2, 6.4, 9.6, 12.8, 16.0, 19.2, 22.4, 25.6]
    assert building.storeys[0].elements == {"column": 24, "slab": 1, "wall": 4, "beam": 20}


def test_single_building_sample_counts_every_element_of_the_file():
    [building] = sample("namuna_bino.ifc").buildings
    assert total(building, "beam") == file_count("namuna_bino.ifc", "IFCBEAM") == 128
    assert total(building, "column") == file_count("namuna_bino.ifc", "IFCCOLUMN") == 118
    assert total(building, "wall") == file_count("namuna_bino.ifc", "IFCWALLSTANDARDCASE") == 90
    assert total(building, "slab") == file_count("namuna_bino.ifc", "IFCSLAB") == 9


def test_complex_sample_has_four_buildings_in_file_order():
    buildings = sample("navroz_majmuasi.ifc").buildings
    assert [(b.name, len(b.storeys)) for b in buildings] == [
        ("Navroz turar-joy binosi", 8), ("Maktab", 3), ("Bog'cha", 2), ("Do'konlar", 1)]
    assert [b.key for b in buildings] == [
        "3A00002Main00000000000", "3A0016eSchool000000000", "3A001d2Kinder000000000", "3A00206Shops0000000000"]
    assert buildings[0].storeys[1].name == "2-qavat: xonadonlar (balkonli)"
    assert buildings[0].storeys[1].elements == {"column": 12, "slab": 5, "wall": 12, "beam": 14, "railing": 4}


def test_complex_sample_elements_add_up_to_the_file():
    buildings = sample("navroz_majmuasi.ifc").buildings
    for category, types in [("column", ["IFCCOLUMN"]), ("wall", ["IFCWALLSTANDARDCASE"]), ("beam", ["IFCBEAM"]),
                            ("slab", ["IFCSLAB"]), ("railing", ["IFCRAILING"])]:
        assert sum(total(b, category) for b in buildings) == file_count("navroz_majmuasi.ifc", *types), category


# --- structure rules ------------------------------------------------------------------------------

BUILDING = "#2=IFCBUILDING('B1',$,'Blok',$,$,$,$,$,.ELEMENT.,$,$,$);"


def test_storeys_are_ordered_by_elevation_not_by_file_order():
    data = "\n".join([BUILDING, storey(12, "'Ikkinchi'", "3.5"), storey(11, "'Birinchi'", "0."),
                      storey(13, "'Yerto''la'", "-3."), storey(14, "'Tom'", "$"),
                      "#20=IFCRELAGGREGATES('R',$,$,$,#2,(#11,#12,#13,#14));"])
    [building] = read_ifc(ifc(data)).buildings
    assert [s.name for s in building.storeys] == ["Yerto'la", "Birinchi", "Ikkinchi", "Tom"]
    assert building.storeys[-1].elevation is None   # unknown height goes last


def test_storey_name_falls_back_to_long_name_then_to_its_id():
    data = "\n".join([BUILDING, storey(11, "$", "0.", "'Level 1'"), storey(12, "''", "1."),
                      "#20=IFCRELAGGREGATES('R',$,$,$,#2,(#11,#12));"])
    assert [s.name for s in read_ifc(ifc(data)).buildings[0].storeys] == ["Level 1", "Qavat #12"]


def test_elements_on_a_space_inside_the_storey_count_for_the_storey():
    data = "\n".join([BUILDING, storey(11), "#12=IFCSPACE('SP',$,'Xona',$,$,$,$,$,.ELEMENT.,.INTERNAL.,$);",
                      "#30=IFCWALL('W1',$,$,$,$,$,$,$,$);", "#31=IFCDOOR('D1',$,$,$,$,$,$,$,$,$,$,$,$);",
                      "#20=IFCRELAGGREGATES('R',$,$,$,#2,(#11));", "#21=IFCRELAGGREGATES('R2',$,$,$,#11,(#12));",
                      "#22=IFCRELCONTAINEDINSPATIALSTRUCTURE('C',$,$,$,(#30),#11);",
                      "#23=IFCRELCONTAINEDINSPATIALSTRUCTURE('C2',$,$,$,(#31),#12);"])
    assert read_ifc(ifc(data)).buildings[0].storeys[0].elements == {"wall": 1, "door": 1}


def test_element_types_are_grouped_into_categories():
    elements = ["IFCWALL", "IFCWALLSTANDARDCASE", "IFCWALLELEMENTEDCASE", "IFCCOLUMNSTANDARDCASE", "IFCSTAIRFLIGHT",
                "IFCSTAIR", "IFCWINDOW", "IFCFURNISHINGELEMENT", "IFCFLOWTERMINAL"]
    lines = [BUILDING, storey(11), "#20=IFCRELAGGREGATES('R',$,$,$,#2,(#11));"]
    lines += [f"#{100 + i}={t}('E{i}',$,$,$,$,$,$,$);" for i, t in enumerate(elements)]
    refs = ",".join(f"#{100 + i}" for i in range(len(elements)))
    lines.append(f"#21=IFCRELCONTAINEDINSPATIALSTRUCTURE('C',$,$,$,({refs}),#11);")
    assert read_ifc(ifc("\n".join(lines))).buildings[0].storeys[0].elements == {
        "wall": 3, "column": 1, "stair": 2, "window": 1, "other": 2}


def test_elements_on_the_site_and_missing_references_are_not_counted():
    data = "\n".join(["#1=IFCSITE('ST',$,'Uchastka',$,$,$,$,$,.ELEMENT.,$,$,$,$,$);", BUILDING, storey(11),
                      "#30=IFCWALL('W1',$,$,$,$,$,$,$,$);", "#31=IFCWALL('W2',$,$,$,$,$,$,$,$);",
                      "#20=IFCRELAGGREGATES('R',$,$,$,#1,(#2));", "#21=IFCRELAGGREGATES('R2',$,$,$,#2,(#11));",
                      "#22=IFCRELCONTAINEDINSPATIALSTRUCTURE('C',$,$,$,(#30,#999),#11);",
                      "#23=IFCRELCONTAINEDINSPATIALSTRUCTURE('C2',$,$,$,(#31),#1);"])
    assert read_ifc(ifc(data)).buildings[0].storeys[0].elements == {"wall": 1}


def test_unlinked_storeys_with_several_buildings_form_an_unnamed_building():
    data = "\n".join([BUILDING, "#3=IFCBUILDING('B2',$,'Ikkinchi',$,$,$,$,$,.ELEMENT.,$,$,$);",
                      "#4=IFCBUILDING('B3',$,'Bo''sh',$,$,$,$,$,.ELEMENT.,$,$,$);",
                      storey(11), storey(12), storey(13), "#20=IFCRELAGGREGATES('R',$,$,$,#3,(#11));"])
    buildings = read_ifc(ifc(data)).buildings
    assert [(b.key, b.name, len(b.storeys)) for b in buildings] == [("B2", "Ikkinchi", 1), ("-", "Nomsiz bino", 2)]


def test_storeys_without_any_building_entity():
    [building] = read_ifc(ifc(storey(11))).buildings
    assert (building.key, building.name, len(building.storeys)) == ("-", "Nomsiz bino", 1)


# --- STEP text details ----------------------------------------------------------------------------

def test_multi_line_entities_quotes_comments_and_escaped_names():
    data = "\n".join([
        "/* eksport: Revit; qavatlar */",
        BUILDING,
        "#11=IFCBUILDINGSTOREY('S1',$,\n  '\\X2\\041F043504400432044B0439\\X0\\ \\X2\\044D044204300436\\X0\\',$,$,\n  $,$,$,.ELEMENT.,\n  0.);",
        "#12=IFCBUILDINGSTOREY('S2',$,'Ark''a /* izoh emas */; tomon',$,$,$,$,$,.ELEMENT.,3.);",
        "#13=IFCBUILDINGSTOREY('S3',$,'Caf\\X\\E9 \\S\\i',$,$,$,$,$,.ELEMENT.,6.);",
        "#14=IFCBUILDINGSTOREY('S4',$,'Yo''lak \\X4\\0001F3E0\\X0\\',$,$,$,$,$,.ELEMENT.,IFCLENGTHMEASURE(9.));",
        "#20=IFCRELAGGREGATES('R',$,$,$,#2,(#11,#12,#13,#14)); /* oxirgi */",
    ])
    storeys = read_ifc(ifc(data)).buildings[0].storeys
    assert [s.name for s in storeys] == ["Первый этаж", "Ark'a /* izoh emas */; tomon", "Café é", "Yo'lak 🏠"]
    assert storeys[3].elevation == 9.0


def test_lower_case_entity_names_are_read():
    data = "#2=IfcBuilding('B1',$,'Blok',$,$,$,$,$,.ELEMENT.,$,$,$);\n" + storey(11)
    assert read_ifc(ifc(data)).buildings[0].name == "Blok"


# --- broken files ---------------------------------------------------------------------------------

def test_file_without_storeys_is_rejected():
    with pytest.raises(IfcError, match=r"^Faylda birorta ham qavat \(IfcBuildingStorey\) topilmadi\.$"):
        read_ifc(ifc(BUILDING))


@pytest.mark.parametrize("content", [b"", b"%PDF-1.7\nbody", ifc(storey(11)).replace(b"DATA;", b"DATA")])
def test_not_an_ifc_model_is_rejected(content):
    with pytest.raises(IfcError) as exc:
        read_ifc(content)
    assert str(exc.value) == BROKEN == "IFC fayl buzilgan yoki IFC formatida emas."


def test_broken_entity_reports_its_line():
    content = ifc("\n".join([BUILDING, storey(11), "#12 IFCWALL('x');", storey(13)]))
    with pytest.raises(IfcError, match=r"^IFC fayl buzilgan: 10-qator atrofida tushunarsiz yozuv\.$"):
        read_ifc(content)


def test_line_numbers_stay_right_after_multi_line_comments():
    content = ifc("\n".join(["/* bir\nikki\nuch */", BUILDING, "garbage;"]))
    with pytest.raises(IfcError, match="12-qator"):
        read_ifc(content)


def test_truncated_file_is_rejected():
    content = ifc("\n".join([BUILDING, storey(11)])).split(b"ENDSEC;\nEND-ISO")[0][:-20]
    with pytest.raises(IfcError, match="buzilgan"):
        read_ifc(content)


@pytest.mark.parametrize("body", ["(", "('S1',$,'Q',$", "('S1',$,'Q'))", "('S1',$,.ELEM,1)"])
def test_broken_arguments_of_a_needed_entity_are_rejected(body):
    with pytest.raises(IfcError) as exc:
        read_ifc(ifc(f"#11=IFCBUILDINGSTOREY{body};"))
    assert str(exc.value) in (BROKEN, "IFC fayl buzilgan: 8-qator atrofida tushunarsiz yozuv.")


def test_unclosed_string_full_of_quotes_fails_fast():
    """A regex that can split '' both ways would take years here; the possessive patterns stay linear."""
    content = ifc(BUILDING + "\n#11=IFCBUILDINGSTOREY('" + "''" * 50_000 + "a;b" * 10_000)
    started = time.perf_counter()
    with pytest.raises(IfcError):
        read_ifc(content)
    assert time.perf_counter() - started < 1
