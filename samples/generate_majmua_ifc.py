"""
Namuna IFC fayl generatori: "Navro'z" turar-joy majmuasi.

  python samples/generate_majmua_ifc.py   ->  samples/navroz_majmuasi.ifc

Tarkibi:
  - Asosiy bino: 8 qavatli turar-joy, juft qavatlarda (2, 4, 6, 8) balkonlar
  - Uchastkada: maktab (3 qavat), bog'cha (2 qavat), do'konlar (1 qavat),
    avtoturargoh (60 joy), bolalar maydonchasi
Har bir ob'ekt IfcLocalPlacement (koordinata) va IfcElementQuantity (o'lcham) bilan.
"""
from pathlib import Path

OUT = Path(__file__).with_name("navroz_majmuasi.ifc")
lines, n = [], [100]


def e(text):
    n[0] += 1
    lines.append(f"#{n[0]}={text};")
    return f"#{n[0]}"


def q(text):
    """IFC (STEP) satri ichida apostrof ikkilanadi: Bog'cha -> Bog''cha"""
    return text.replace("'", "''")


_gid_seq = [0]


def gid(tag):
    """Noyob 22 belgili GlobalId: tartib raqami + teg."""
    _gid_seq[0] += 1
    return ("3A" + format(_gid_seq[0], "05x") + tag.replace("-", "").replace(" ", "") + "0" * 22)[:22]


def placement(x, y, z=0.0):
    pt = e(f"IFCCARTESIANPOINT(({x:.1f},{y:.1f},{z:.1f}))")
    ax = e(f"IFCAXIS2PLACEMENT3D({pt},$,$)")
    return e(f"IFCLOCALPLACEMENT($,{ax})")


def quantities(obj, length, width, extra=None):
    qs = [e(f"IFCQUANTITYLENGTH('Uzunlik',$,$,{length:.1f})"), e(f"IFCQUANTITYLENGTH('Kenglik',$,$,{width:.1f})")]
    if extra:
        qs += [e(f"IFCQUANTITYCOUNT('{k}',$,$,{v:.1f})") for k, v in extra.items()]
    eq = e(f"IFCELEMENTQUANTITY('{gid('Q' + obj[1:])}',$,'Olchamlar',$,$,({','.join(qs)}))")
    e(f"IFCRELDEFINESBYPROPERTIES('{gid('D' + obj[1:])}',$,$,$,({obj}),{eq})")


site = e(f"IFCSITE('{gid('Site')}',$,'Navroz uchastkasi',$,$,{placement(0, 0)},$,$,.ELEMENT.,$,$,$,$,$)")
buildings = []


def building(tag, name, x, y, length, width, storeys):
    """Bino + qavatlar (IfcRelAggregates orqali bog'langan)."""
    b = e(f"IFCBUILDING('{gid(tag)}',$,'{q(name)}',$,$,{placement(x, y)},$,$,.ELEMENT.,$,$,$)")
    quantities(b, length, width)
    sts = []
    for f, (sname, elems) in enumerate(storeys, 1):
        st = e(f"IFCBUILDINGSTOREY('{gid(tag + 'S' + str(f))}',$,'{q(sname)}',$,$,{placement(x, y, (f - 1) * 3.2)},$,$,.ELEMENT.,{(f - 1) * 3.2:.1f})")
        sts.append(st)
        refs = []
        for etype, ename, count in elems:
            for k in range(count):
                refs.append(e(f"{etype}('{gid(tag + str(f) + ename[:3] + str(k))}',$,'{q(ename)} {f}.{k + 1}',$,$,$,$,$)"))
        if refs:
            e(f"IFCRELCONTAINEDINSPATIALSTRUCTURE('{gid(tag + 'R' + str(f))}',$,$,$,({','.join(refs)}),{st})")
    e(f"IFCRELAGGREGATES('{gid(tag + 'AG')}',$,$,$,{b},({','.join(sts)}))")
    buildings.append(b)
    return b


# --- Asosiy bino: 8 qavat, juft qavatlarda balkon ---
main_floors = []
for f in range(1, 9):
    elems = [("IFCCOLUMN", "Ustun", 12), ("IFCSLAB", "Plita", 1), ("IFCWALLSTANDARDCASE", "Devor", 12), ("IFCBEAM", "Tosin", 14)]
    if f % 2 == 0:
        elems += [("IFCSLAB", "Balkon plitasi", 4), ("IFCRAILING", "Balkon panjarasi", 4)]
    main_floors.append((f"{f}-qavat: xonadonlar" + (" (balkonli)" if f % 2 == 0 else ""), elems))
building("Main", "Navroz turar-joy binosi", 0, 0, 18, 11, main_floors)

# --- Uchastkadagi binolar ---
building("School", "Maktab", -34, 22, 30, 14,
         [(f"Maktab {f}-qavat", [("IFCCOLUMN", "Ustun", 16), ("IFCWALLSTANDARDCASE", "Devor", 14)]) for f in range(1, 4)])
building("Kinder", "Bog'cha", 32, 20, 22, 14,
         [(f"Bog'cha {f}-qavat", [("IFCCOLUMN", "Ustun", 10), ("IFCWALLSTANDARDCASE", "Devor", 12)]) for f in range(1, 3)])
building("Shops", "Do'konlar", -32, -6, 26, 9,
         [("Do'konlar 1-qavat", [("IFCCOLUMN", "Ustun", 8), ("IFCWALLSTANDARDCASE", "Devor", 6)])])

# --- Uchastkadagi ochiq maydonlar (IfcBuildingElementProxy, uchastkaga biriktirilgan) ---
parking = e(f"IFCBUILDINGELEMENTPROXY('{gid('Parking')}',$,'Avtoturargoh',$,$,{placement(33, -16)},$,$,$)")
quantities(parking, 30, 18, {"Joylar soni": 60})
playground = e(f"IFCBUILDINGELEMENTPROXY('{gid('Play')}',$,'Bolalar maydonchasi',$,$,{placement(0, -26)},$,$,$)")
quantities(playground, 16, 12)
e(f"IFCRELCONTAINEDINSPATIALSTRUCTURE('{gid('SiteRel')}',$,$,$,({parking},{playground}),{site})")
e(f"IFCRELAGGREGATES('{gid('SiteAG')}',$,$,$,{site},({','.join(buildings)}))")

header = """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('ViewDefinition [CoordinationView]'),'2;1');
FILE_NAME('navroz_majmuasi.ifc','2026-11-11T12:00:00',('ARIN'),('ARIN Construction'),'','ARIN BIM Export','');
FILE_SCHEMA(('IFC2X3'));
ENDSEC;
DATA;
#1=IFCPROJECT('3Arin0Navroz0000000001',$,'Navroz turar-joy majmuasi',$,$,$,$,$,$);"""
OUT.write_text(header + "\n" + "\n".join(lines) + "\nENDSEC;\nEND-ISO-10303-21;\n", encoding="utf-8")
print(f"{OUT.name}: {len(lines)} ta yozuv")
