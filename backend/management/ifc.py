"""Read an IFC (STEP) file into buildings -> storeys -> element counts — a pure function, no database.

Only what the site pages need is read: no geometry, though each element gets a fingerprint of it (21.1). An IFC file is a list of entities:

    #116=IFCBUILDINGSTOREY('guid',$,'1-qavat',$,$,#115,$,$,.ELEMENT.,0.0);
    #497=IFCRELAGGREGATES('guid',$,$,$,#108,(#116,#160));          building #108 has storeys #116, #160
    #156=IFCRELCONTAINEDINSPATIALSTRUCTURE('guid',$,$,$,(#117,#118),#116);   walls #117, #118 are on storey #116

Every pattern below is possessive (*+, ++): a broken file (an unclosed string) is rejected in linear time
instead of making the regex engine try every way to split it.
"""
import hashlib
import re
from dataclasses import dataclass, field

from core.validators import IFC_SCHEMA_RE


class IfcError(ValueError):
    """The file cannot be read as an IFC model; the message is shown to the user."""


@dataclass
class Element:
    key: str            # IFC GlobalId: how the element is found again in a later version of the model (20.1)
    ifc_type: str       # e.g. "IFCWALL"
    name: str
    # what the element is, apart from its GlobalId, owner history and name: its own attributes and everything
    # they refer to (placement, shape, profile...) — the same however the file numbers its entities (21.1)
    fingerprint: str = ""


@dataclass
class Storey:
    name: str
    elevation: float | None
    step_id: int | None = None   # the storey's #n in the file: the 3D viewer finds its elements by it (17.4)
    elements: dict[str, int] = field(default_factory=dict)   # category -> count, see CATEGORIES
    # every element of the storey with its GlobalId, parts of an assembled element (IfcStair -> its flights)
    # included: the counts above stay what they were, a list of what can be tracked one by one (20.1)
    items: list[Element] = field(default_factory=list)


@dataclass
class Building:
    key: str            # GlobalId (or UNNAMED_KEY): how the user's choice comes back when a file has several
    name: str
    storeys: list[Storey]


@dataclass
class IfcModel:
    schema: str
    buildings: list[Building]


# Element type -> category. Subtypes ("...STANDARDCASE", "...ELEMENTEDCASE") belong to their base type.
CATEGORIES = {
    "IFCWALL": "wall", "IFCCOLUMN": "column", "IFCBEAM": "beam", "IFCSLAB": "slab", "IFCDOOR": "door",
    "IFCWINDOW": "window", "IFCSTAIR": "stair", "IFCSTAIRFLIGHT": "stair", "IFCRAILING": "railing",
    "IFCROOF": "roof", "IFCRAMP": "ramp", "IFCRAMPFLIGHT": "ramp", "IFCPLATE": "plate", "IFCMEMBER": "member",
    "IFCCOVERING": "covering", "IFCCURTAINWALL": "curtain_wall", "IFCFOOTING": "footing", "IFCPILE": "pile",
}
OTHER = "other"
UNNAMED_KEY = "-"   # storeys linked to no building; "-" never occurs in an IFC GlobalId
SUBTYPE_SUFFIXES = ("STANDARDCASE", "ELEMENTEDCASE")

_STRING = r"'(?:[^']++|'')*+'"
_COMMENT_OR_STRING = re.compile(rf"({_STRING})|/\*.*?\*/", re.S)
# One entity: #id = TYPE ( ... ) ;   The body may hold strings with ; inside and may span lines.
_ENTITY = re.compile(rf"\s*+#(\d++)\s*+=\s*+([A-Za-z0-9_]*+)\s*+((?:{_STRING}|[^';]++)*+);")
_DATA_START = re.compile(r"ENDSEC\s*;\s*DATA\s*;")
_END = re.compile(r"\s*+ENDSEC\s*;")
_SPACE = re.compile(r"\s*+")

_NEEDED = {"IFCBUILDING", "IFCBUILDINGSTOREY", "IFCRELAGGREGATES", "IFCRELCONTAINEDINSPATIALSTRUCTURE"}
BROKEN = "IFC fayl buzilgan yoki IFC formatida emas."


class _Ref(int):
    """#123 in the file."""


def read_ifc(data: bytes) -> IfcModel:
    text = data.decode("latin-1")   # STEP is 7-bit text; non-ASCII names are escaped (\X2\...), see _decode
    schema_match = IFC_SCHEMA_RE.search(data[:64 * 1024])
    start = _DATA_START.search(text)
    if not schema_match or not start:
        raise IfcError(BROKEN)
    schema = schema_match.group(1).decode("ascii", "replace").strip().upper()

    text, types, starts, needed = _entities(text, start.end())
    body = lambda entity: _body(text, starts[entity])   # noqa: E731
    buildings = _buildings(types, needed, body, _Fingerprints(types, body))
    if not buildings:
        raise IfcError("Faylda birorta ham qavat (IfcBuildingStorey) topilmadi.")
    return IfcModel(schema=schema, buildings=buildings)


def _entities(text: str, pos: int):
    """(text, id -> type and id -> start for every entity, id -> (type, raw body) for the four types read further).

    Only an entity's start is kept for the rest — an int, not its text — so a large file is not held twice;
    the few bodies needed later (the elements' GlobalId and name) are read again from there."""
    if "/*" in text:   # comments are rare in exports; strip them (keeping strings, which may contain "/*")
        text = text[:pos] + _COMMENT_OR_STRING.sub(_blank_comment, text[pos:])
    types: dict[int, str] = {}
    starts: dict[int, int] = {}
    needed: dict[int, tuple[str, str]] = {}
    while True:
        match = _ENTITY.match(text, pos)
        if not match:
            if _END.match(text, pos):
                return text, types, starts, needed
            line = text.count("\n", 0, _SPACE.match(text, pos).end()) + 1
            raise IfcError(f"IFC fayl buzilgan: {line}-qator atrofida tushunarsiz yozuv.")
        entity_id, entity_type, body = int(match.group(1)), match.group(2).upper(), match.group(3)
        types[entity_id] = entity_type
        starts[entity_id] = match.start()
        if entity_type in _NEEDED:
            needed[entity_id] = (entity_type, body)
        pos = match.end()


def _body(text: str, start: int) -> str:
    return _ENTITY.match(text, start).group(3)


def _blank_comment(match: re.Match) -> str:
    """Keep strings; a comment becomes as many line breaks as it had, so error line numbers stay right."""
    return match.group(1) or "\n" * match.group(0).count("\n") or " "


def _buildings(types: dict[int, str], needed: dict[int, tuple[str, str]], body, fingerprints) -> list[Building]:
    attrs = {i: _args(raw) for i, (_, raw) in needed.items()}
    of_type = {t: [i for i, (kind, _) in needed.items() if kind == t] for t in _NEEDED}

    parent: dict[int, int] = {}        # child -> parent along IfcRelAggregates (site > building > storey > space)
    parts_of: dict[int, list[int]] = {}   # the other way round: an assembled element -> its parts
    for rel in of_type["IFCRELAGGREGATES"]:
        whole, parts = _at(attrs[rel], 4), _at(attrs[rel], 5)
        if isinstance(whole, _Ref) and isinstance(parts, list):
            for part in parts:
                if isinstance(part, _Ref):
                    parent[part] = whole
                    parts_of.setdefault(whole, []).append(part)

    def nearest(entity: int, wanted: str) -> int | None:
        seen = set()
        while entity is not None and entity not in seen:
            if types.get(entity) == wanted:
                return entity
            seen.add(entity)
            entity = parent.get(entity)
        return None

    storeys = {i: Storey(name=_storey_name(attrs[i], i), elevation=_number(_at(attrs[i], 9)), step_id=i)
               for i in of_type["IFCBUILDINGSTOREY"]}
    for rel in of_type["IFCRELCONTAINEDINSPATIALSTRUCTURE"]:
        elements, structure = _at(attrs[rel], 4), _at(attrs[rel], 5)
        storey = nearest(structure, "IFCBUILDINGSTOREY") if isinstance(structure, _Ref) else None
        if storey is None or not isinstance(elements, list):
            continue   # elements on the site itself, or on a space outside any storey: not a floor's work
        counts = storeys[storey].elements
        for element in elements:
            if isinstance(element, _Ref) and element in types:
                category = _category(types[element])
                counts[category] = counts.get(category, 0) + 1
                _collect(element, types, parts_of, body, fingerprints, storeys[storey].items, set())

    building_ids = of_type["IFCBUILDING"]
    by_building: dict[int | None, list[int]] = {}
    for storey_id in storeys:
        owner = nearest(parent.get(storey_id), "IFCBUILDING")
        if owner is None and len(building_ids) == 1:
            owner = building_ids[0]   # storeys not linked to anything belong to the file's only building
        by_building.setdefault(owner, []).append(storey_id)

    result = []
    for owner in [*building_ids, None]:
        ids = by_building.get(owner)
        if not ids:
            continue   # a building without storeys cannot be matched to a site's floors
        ordered = sorted(ids, key=lambda i: (storeys[i].elevation is None, storeys[i].elevation or 0, i))
        if owner is None:
            key, name = UNNAMED_KEY, "Nomsiz bino"
        else:
            key = _text(_at(attrs[owner], 0)) or f"#{owner}"
            name = _text(_at(attrs[owner], 2)) or _text(_at(attrs[owner], 7)) or f"Bino #{owner}"
        result.append(Building(key=key, name=name, storeys=[storeys[i] for i in ordered]))
    return result


def _collect(entity: int, types, parts_of, body, fingerprints, items: list[Element], seen: set) -> None:
    """The element and, under it, its parts. One without a GlobalId cannot be tracked and is left out."""
    if entity in seen or entity not in types:
        return
    seen.add(entity)
    args = _args(body(entity))
    key = _text(_at(args, 0))
    if key:
        items.append(Element(key=key, ifc_type=types[entity], name=_text(_at(args, 2)),
                             fingerprint=fingerprints.of_element(entity, args)))
    for part in parts_of.get(entity, ()):
        _collect(part, types, parts_of, body, fingerprints, items, seen)


class _Fingerprints:
    """Merkle hashes: an entity's hash covers its type, its values and the hashes of what it refers to, so #n numbers
    drop out. Each entity is hashed once (shared placements, contexts) and the walk uses its own stack, as a placement
    or boolean chain can be deeper than Python's recursion limit. Numbers are rounded to 6 decimals: an exporter
    writing 0.30000000000000004 instead of 0.3 has not moved anything. A reference back into the chain being hashed
    (not valid STEP, but possible in a broken file) counts as a fixed token instead of looping."""

    SKIPPED = {"IFCOWNERHISTORY"}   # who / when exported it: changes on every save, the element does not

    def __init__(self, types: dict[int, str], body):
        self.types, self.body = types, body
        self.done: dict[int, str] = {}

    def of_element(self, entity: int, args: list) -> str:
        own = args[3:]   # without GlobalId (the key), OwnerHistory (export noise) and Name (compared by itself)
        for ref in _refs(own):
            self._hash(ref)
        return self._digest(self.types[entity], own)

    def _hash(self, root: int) -> None:
        stack, parsed = [(root, False)], {}
        while stack:
            entity, ready = stack.pop()
            if entity in self.done:
                continue
            if not ready:
                if entity in parsed:
                    continue   # already being hashed further up this chain
                parsed[entity] = args = (_args(self.body(entity))
                                         if entity in self.types and self.types[entity] not in self.SKIPPED else None)
                stack.append((entity, True))
                stack.extend((ref, False) for ref in _refs(args or ()) if ref not in self.done and ref not in parsed)
            else:
                args = parsed[entity]
                self.done[entity] = "-" if args is None else self._digest(self.types[entity], args)

    def _digest(self, entity_type: str, args: list) -> str:
        text = entity_type + _canonical(args, self.done)
        return hashlib.blake2b(text.encode("utf-8"), digest_size=8).hexdigest()


def _refs(value):
    if isinstance(value, _Ref):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from _refs(item)


def _canonical(value, done: dict[int, str]) -> str:
    if isinstance(value, _Ref):
        return "#" + done.get(value, "?")   # "?": a loop back into the chain or a missing entity
    if isinstance(value, list):
        return "(" + ",".join(_canonical(item, done) for item in value) + ")"
    if value is None:
        return "$"
    if isinstance(value, _Enum):
        return "." + value + "."
    if isinstance(value, str):
        return repr(value)
    number = round(float(value), 6)
    return repr(number + 0.0 if number else 0.0)   # 9 and 9. are one number; -0.0 is 0.0


def _storey_name(args: list, entity_id: int) -> str:
    return _text(_at(args, 2)) or _text(_at(args, 7)) or f"Qavat #{entity_id}"   # Name, else LongName


def _category(entity_type: str) -> str:
    for suffix in SUBTYPE_SUFFIXES:
        if entity_type.endswith(suffix):
            entity_type = entity_type[: -len(suffix)]
            break
    return CATEGORIES.get(entity_type, OTHER)


def _at(args: list, index: int):
    return args[index] if index < len(args) else None


def _text(value) -> str:
    return value.strip() if isinstance(value, str) and not isinstance(value, _Enum) else ""


def _number(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, _Ref) else None


# --- STEP values ------------------------------------------------------------------------------------

class _Enum(str):
    """.ELEMENT. in the file."""


_TOKEN = re.compile(rf"\s*+(?:({_STRING})|#(\d++)|(\.[A-Za-z0-9_]++\.)|([-+]?[0-9][0-9.Ee+-]*+)|([A-Za-z0-9_]++)\s*+\(|"
                    r"(\()|(\))|(,)|(\$|\*))")


def _args(body: str) -> list:
    """'(a,#2,(#3,#4),.X.,1.5)' -> ['a', _Ref(2), [_Ref(3), _Ref(4)], _Enum('X'), 1.5].

    A typed value such as IFCLENGTHMEASURE(9.) becomes its value (9.0)."""
    stack: list[list] = []
    result: list | None = None
    pos = 0
    while pos < len(body):
        match = _TOKEN.match(body, pos)
        if not match:
            if body[pos:].strip() == "":
                break
            raise IfcError(BROKEN)
        pos = match.end()
        string, ref, enum, number, typed, opened, closed, _, empty = match.groups()
        if opened is not None or typed is not None:
            stack.append([])
        elif closed is not None:
            if not stack:
                raise IfcError(BROKEN)
            done = stack.pop()
            if _is_typed(done):
                done = done[1] if len(done) > 1 else None
            if stack:
                stack[-1].append(done)
            else:
                result = done
        elif stack:
            if string is not None:
                stack[-1].append(_decode(string[1:-1]))
            elif ref is not None:
                stack[-1].append(_Ref(int(ref)))
            elif enum is not None:
                stack[-1].append(_Enum(enum.strip(".")))
            elif number is not None:
                stack[-1].append(_to_number(number))
            elif empty is not None:
                stack[-1].append(None)
        if typed is not None:
            stack[-1].append(_TYPED)
    if result is None or stack:
        raise IfcError(BROKEN)
    return result


_TYPED = object()   # first item of a typed value such as IFCLABEL('x') -> the value itself


def _is_typed(items: list) -> bool:
    return bool(items) and items[0] is _TYPED


def _to_number(token: str) -> float | int:
    try:
        return int(token) if token.lstrip("+-").isdigit() else float(token)
    except ValueError:
        raise IfcError(BROKEN) from None


_ESCAPE = re.compile(r"\\X2\\((?:[0-9A-Fa-f]{4})*+)\\X0\\|\\X4\\((?:[0-9A-Fa-f]{8})*+)\\X0\\|\\X\\([0-9A-Fa-f]{2})|"
                     r"\\S\\(.)|\\P[A-Z]?\\|\\\\")


def _decode(raw: str) -> str:
    """STEP string -> text: '' is a quote; \\X2\\0423\\X0\\ is UTF-16 ('У'); \\X\\E9 is Latin-1; \\S\\a is a+128."""
    raw = raw.replace("''", "'")
    if "\\" not in raw:
        return raw

    def replace(match: re.Match) -> str:
        x2, x4, x1, s = match.group(1), match.group(2), match.group(3), match.group(4)
        if x2 is not None:
            return "".join(chr(int(x2[i:i + 4], 16)) for i in range(0, len(x2), 4))
        if x4 is not None:
            return "".join(chr(int(x4[i:i + 8], 16)) for i in range(0, len(x4), 8))
        if x1 is not None:
            return chr(int(x1, 16))
        if s is not None:
            return chr(ord(s) + 128)
        return "\\" if match.group(0) == "\\\\" else ""   # \PA\ code-page switches carry no text

    return _ESCAPE.sub(replace, raw)
