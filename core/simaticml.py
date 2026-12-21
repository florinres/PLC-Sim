"""Export a supported ladder subset as TIA Portal V18 SimaticML."""
from collections import defaultdict
import re
from xml.etree import ElementTree as ET

from core.library import COMPONENT_TYPES
from core.validation import duplicate_output_tags

ENGINEERING_VERSION = "V18"
INTERFACE_NAMESPACE = "http://www.siemens.com/automation/Openness/SW/Interface/v5"
NETWORK_NAMESPACE = "http://www.siemens.com/automation/Openness/SW/NetworkSource/FlgNet/v4"

_PARTS = {
    "no": ("Contact", False),
    "nc": ("Contact", True),
    "coil": ("Coil", False),
    "set": ("SCoil", False),
    "reset": ("RCoil", False),
}
_POWER = ("powerrail",)


class SimaticMLExportError(ValueError):
    """Raised when a circuit cannot be represented by the supported export subset."""


class _Ids:
    def __init__(self):
        self.value = 1

    def next(self):
        value = format(self.value, "X")
        self.value += 1
        return value


class _NetworkIds:
    def __init__(self):
        self.value = 0

    def next(self):
        self.value += 1
        return str(self.value)


def _identifier(tag):
    name = re.sub(r"[^A-Za-z0-9_]", "_", tag)
    if not name or not re.match(r"[A-Za-z_]", name):
        name = f"Tag_{name}"
    return name


def _build_tag_names(circuit):
    inputs, outputs = set(), set()
    for component in circuit.components:
        spec = COMPONENT_TYPES[component.type]
        logic = spec["logic"]
        tag = component.tag.strip()
        if not tag:
            if logic in ("no", "nc", "coil", "set", "reset"):
                raise SimaticMLExportError(
                    f"Componenta {component.id} ({component.type}) nu are adresă/tag."
                )
            continue
        if logic in ("no", "nc"):
            inputs.add(tag)
        if logic in ("coil", "set", "reset"):
            outputs.add(tag)

    duplicates = duplicate_output_tags(circuit)
    if duplicates:
        details = "; ".join(f"{tag}: {', '.join(ids)}" for tag, ids in duplicates.items())
        raise SimaticMLExportError(f"Adrese de ieșire duplicate: {details}")

    aliases = {}
    seen = {}
    for tag in sorted(inputs | outputs):
        alias = _identifier(tag)
        if alias in seen and seen[alias] != tag:
            raise SimaticMLExportError(
                f"Tag-urile „{seen[alias]}” și „{tag}” devin același nume de pin ({alias})."
            )
        aliases[tag] = alias
        seen[alias] = tag
    return aliases, inputs - outputs, outputs - inputs, inputs & outputs


def _validate_wires(circuit, components):
    seen = set()
    for wire in circuit.wires:
        source_id, source_port = wire.src
        target_id, target_port = wire.dst
        edge = (wire.src, wire.dst)
        if edge in seen:
            raise SimaticMLExportError(
                f"Fir duplicat: {source_id}.{source_port} → {target_id}.{target_port}."
            )
        seen.add(edge)
        if source_id not in components or target_id not in components:
            raise SimaticMLExportError(
                f"Firul {wire.src} → {wire.dst} indică o componentă inexistentă."
            )

        source_spec = COMPONENT_TYPES[components[source_id].type]
        target_spec = COMPONENT_TYPES[components[target_id].type]
        source_ports = {name for name, _ in source_spec["outputs"]}
        target_ports = {name for name, _ in target_spec["inputs"]}
        if source_port not in source_ports or target_port not in target_ports:
            raise SimaticMLExportError(
                f"Fir invalid: {source_id}.{source_port} → {target_id}.{target_port}."
            )


def _rungs(circuit, components):
    nodes = {
        component_id
        for component_id, component in components.items()
        if COMPONENT_TYPES[component.type]["logic"] not in ("rail_l", "rail_r")
        and COMPONENT_TYPES[component.type]["kind"] != "note"
    }
    parent = {node: node for node in nodes}

    def find(node):
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    def join(left, right):
        left_root, right_root = find(left), find(right)
        if left_root != right_root:
            parent[right_root] = left_root

    for wire in circuit.wires:
        if wire.src[0] in nodes and wire.dst[0] in nodes:
            join(wire.src[0], wire.dst[0])

    groups = defaultdict(set)
    for node in nodes:
        groups[find(node)].add(node)
    return sorted(
        groups.values(),
        key=lambda group: (
            min(components[node].y for node in group),
            min(components[node].x for node in group),
        ),
    )


def _check_supported(circuit, components):
    unsupported = []
    for component in circuit.components:
        spec = COMPONENT_TYPES[component.type]
        logic = spec["logic"]
        if spec["kind"] == "note" or logic in ("rail_l", "rail_r"):
            continue
        if logic not in _PARTS or spec["kind"] not in ("contact", "coil", "load"):
            unsupported.append(f"{component.id} ({component.type})")
    if unsupported:
        raise SimaticMLExportError(
            "Exportul V18 nu suportă încă: " + ", ".join(unsupported)
            + ". Sunt acceptate contacte NO/NC și bobine normală/SET/RESET."
        )

    if not any(COMPONENT_TYPES[c.type]["logic"] == "rail_l" for c in circuit.components):
        raise SimaticMLExportError("Circuitul nu conține șina stângă (L+).")
    if not any(COMPONENT_TYPES[c.type]["logic"] == "rail_r" for c in circuit.components):
        raise SimaticMLExportError("Circuitul nu conține șina dreaptă (L-).")

    for wire in circuit.wires:
        source_logic = COMPONENT_TYPES[components[wire.src[0]].type]["logic"]
        target_logic = COMPONENT_TYPES[components[wire.dst[0]].type]["logic"]
        if source_logic == "rail_r" or target_logic == "rail_l":
            raise SimaticMLExportError(
                f"Conexiune cu direcție invalidă: {wire.src} → {wire.dst}."
            )
        if source_logic in ("coil", "set", "reset") and target_logic != "rail_r":
            raise SimaticMLExportError(
                f"Bobina {wire.src[0]} trebuie să fie la capătul ramurii."
            )
        if target_logic == "rail_r" and source_logic not in ("coil", "set", "reset"):
            raise SimaticMLExportError("Fiecare ramură trebuie să se termine într-o bobină.")


def _validate_rung(group, circuit, components):
    group_wires = [
        wire for wire in circuit.wires
        if wire.src[0] in group or wire.dst[0] in group
    ]
    incoming = defaultdict(list)
    outgoing = defaultdict(list)
    has_left_rail, has_right_rail = False, False
    graph = {node: set() for node in group}

    for wire in group_wires:
        source_id, source_port = wire.src
        target_id, target_port = wire.dst
        source_logic = COMPONENT_TYPES[components[source_id].type]["logic"]
        target_logic = COMPONENT_TYPES[components[target_id].type]["logic"]
        if source_logic == "rail_l":
            has_left_rail = True
            incoming[(target_id, target_port)].append(_POWER)
        elif target_logic == "rail_r":
            has_right_rail = True
        elif source_id in group and target_id in group:
            incoming[(target_id, target_port)].append(
                ("component", source_id, source_port)
            )
            outgoing[(source_id, source_port)].append((target_id, target_port))
            graph[source_id].add(target_id)

    if not has_left_rail or not has_right_rail:
        raise SimaticMLExportError(
            "Fiecare rung exportat trebuie alimentat de L+ și să se termine la L-."
        )

    indegree = {node: 0 for node in group}
    for targets in graph.values():
        for target in targets:
            indegree[target] += 1
    ready = [node for node, degree in indegree.items() if degree == 0]
    visited = 0
    while ready:
        source = ready.pop()
        visited += 1
        for target in graph[source]:
            indegree[target] -= 1
            if indegree[target] == 0:
                ready.append(target)
    if visited != len(group):
        raise SimaticMLExportError("Exportul nu acceptă bucle în conexiunile unui rung.")

    for node in group:
        spec = COMPONENT_TYPES[components[node].type]
        for port, _ in spec["inputs"]:
            if not incoming[(node, port)]:
                raise SimaticMLExportError(
                    f"Intrarea {node}.{port} nu este alimentată din L+ sau din altă componentă."
                )
        logic = spec["logic"]
        if logic in ("no", "nc") and not outgoing[(node, "out")]:
            raise SimaticMLExportError(f"Contactul {node} nu continuă către o altă componentă.")
        if logic in ("coil", "set", "reset") and not any(
            wire.src[0] == node
            and wire.src[1] == "out"
            and COMPONENT_TYPES[components[wire.dst[0]].type]["logic"] == "rail_r"
            for wire in group_wires
        ):
            raise SimaticMLExportError(f"Bobina {node} nu este conectată la șina dreaptă.")

    return incoming


def _sub(parent, name, text=None, **attributes):
    element = ET.SubElement(parent, name, attributes)
    if text is not None:
        element.text = str(text)
    return element


def _text_object(parent, ids, composition, text=""):
    item = _sub(parent, "MultilingualText", ID=ids.next(), CompositionName=composition)
    objects = _sub(item, "ObjectList")
    entry = _sub(objects, "MultilingualTextItem", ID=ids.next(), CompositionName="Items")
    attributes = _sub(entry, "AttributeList")
    _sub(attributes, "Culture", "en-US")
    _sub(attributes, "Text", text)


def _connector(parent, connector):
    if connector == _POWER:
        _sub(parent, "Powerrail")
    elif connector[0] == "ident":
        _sub(parent, "IdentCon", UId=connector[1])
    else:
        _sub(parent, "NameCon", UId=connector[1], Name=connector[2])


def _network_source(parent, group, incoming, components, aliases, ids, circuit_wires):
    source = _sub(parent, "NetworkSource")
    flgnet = _sub(source, "FlgNet", xmlns=NETWORK_NAMESPACE)
    parts = _sub(flgnet, "Parts")
    wires = _sub(flgnet, "Wires")
    network_ids = _NetworkIds()
    part_ids, access_ids = {}, {}

    for node in sorted(group, key=lambda value: (components[value].x, components[value].y, value)):
        component = components[node]
        spec = COMPONENT_TYPES[component.type]
        logic = spec["logic"]
        part_name, negated = _PARTS[logic]
        part_uid = network_ids.next()
        part_ids[node] = part_uid
        tag = component.tag.strip()

        access_uid = network_ids.next()
        access_ids[node] = access_uid
        access = _sub(parts, "Access", Scope="LocalVariable", UId=access_uid)
        symbol = _sub(access, "Symbol")
        _sub(symbol, "Component", Name=aliases[tag])

        part = _sub(parts, "Part", Name=part_name, UId=part_uid)
        if negated:
            _sub(part, "Negated", Name="operand")

    sources = defaultdict(list)

    def source_connector(source):
        if source[0] == "component":
            return ("name", part_ids[source[1]], source[2])
        return source

    for (node, port), inputs in incoming.items():
        target_uid = part_ids[node]
        if len(inputs) == 1:
            sources[source_connector(inputs[0])].append(("name", target_uid, port))
            continue

        gate_uid = network_ids.next()
        gate = _sub(parts, "Part", Name="O", UId=gate_uid)
        _sub(gate, "TemplateValue", len(inputs), Name="Card", Type="Cardinality")
        for index, connector in enumerate(inputs, start=1):
            gate_pin = ("name", gate_uid, f"in{index}")
            sources[source_connector(connector)].append(gate_pin)
        sources[("name", gate_uid, "out")].append(("name", target_uid, port))

    for wire in circuit_wires:
        source_id, source_port = wire.src
        target_id, _ = wire.dst
        if (
            source_id in group
            and target_id in components
            and COMPONENT_TYPES[components[target_id].type]["logic"] == "rail_r"
        ):
            sources[("name", part_ids[source_id], source_port)].append(_POWER)

    for node, access_uid in access_ids.items():
        sources[("ident", access_uid)].append(("name", part_ids[node], "operand"))

    for source_connector, destinations in sources.items():
        wire = _sub(wires, "Wire", UId=network_ids.next())
        _connector(wire, source_connector)
        for destination in destinations:
            _connector(wire, destination)

    _sub(parent, "ProgrammingLanguage", "LAD")


def _interface(block, aliases, inputs, outputs, inouts):
    interface = _sub(block, "Interface")
    sections = _sub(interface, "Sections", xmlns=INTERFACE_NAMESPACE)
    for name, tags in (("Input", inputs), ("Output", outputs), ("InOut", inouts)):
        section = _sub(sections, "Section", Name=name)
        for tag in sorted(tags):
            member = _sub(section, "Member", Name=aliases[tag], Datatype="Bool")
            comment = _sub(member, "Comment")
            _sub(comment, "MultiLanguageText", f"Simulator tag: {tag}", Lang="en-US")
    for name in ("Temp", "Constant"):
        _sub(sections, "Section", Name=name)
    returns = _sub(sections, "Section", Name="Return")
    _sub(returns, "Member", Name="Ret_Val", Datatype="Void")


def generate_simaticml(circuit, block_name="PLC_Sim", block_number=1):
    """Return a V18 FC XML document for simple NO/NC contact and coil networks."""
    unknown_types = sorted({
        component.type for component in circuit.components
        if component.type not in COMPONENT_TYPES
    })
    if unknown_types:
        raise SimaticMLExportError(
            "Tipuri de componente necunoscute: " + ", ".join(unknown_types)
        )

    components = {component.id: component for component in circuit.components}
    if len(components) != len(circuit.components):
        raise SimaticMLExportError("Circuitul conține ID-uri de componente duplicate.")

    _validate_wires(circuit, components)
    _check_supported(circuit, components)
    aliases, inputs, outputs, inouts = _build_tag_names(circuit)
    groups = _rungs(circuit, components)
    if not groups:
        raise SimaticMLExportError("Circuitul nu conține runguri de exportat.")

    rungs = [
        (group, _validate_rung(group, circuit, components))
        for group in groups
    ]

    ids = _Ids()
    document = ET.Element("Document")
    _sub(document, "Engineering", version=ENGINEERING_VERSION)
    block = _sub(document, "SW.Blocks.FC", ID="0")
    attributes = _sub(block, "AttributeList")
    _interface(attributes, aliases, inputs, outputs, inouts)
    _sub(attributes, "MemoryLayout", "Optimized")
    _sub(attributes, "Name", block_name)
    _sub(attributes, "Namespace")
    _sub(attributes, "Number", block_number)
    _sub(attributes, "ProgrammingLanguage", "LAD")
    _sub(attributes, "SetENOAutomatically", "false")

    objects = _sub(block, "ObjectList")
    _text_object(objects, ids, "Comment")
    for index, (group, incoming) in enumerate(rungs, start=1):
        unit = _sub(objects, "SW.Blocks.CompileUnit",
                    ID=ids.next(), CompositionName="CompileUnits")
        unit_attributes = _sub(unit, "AttributeList")
        _network_source(
            unit_attributes, group, incoming, components, aliases, ids, circuit.wires
        )
        unit_objects = _sub(unit, "ObjectList")
        _text_object(unit_objects, ids, "Comment")
        _text_object(unit_objects, ids, "Title", f"Rung {index}")
    _text_object(objects, ids, "Title")

    ET.indent(document, space="  ")
    return ET.tostring(document, encoding="utf-8", xml_declaration=True).decode("utf-8")
