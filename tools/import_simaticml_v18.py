"""Import SimaticML FCs or create empty PLC blocks in open TIA Portal V18."""
import argparse
import json
import os
from dataclasses import dataclass
from pathlib import Path
import sys
import tempfile
from typing import Any
from xml.etree import ElementTree as ET


class TiaImportError(RuntimeError):
    """Raised when an import or operation on the selected TIA target is unsafe."""


@dataclass(frozen=True)
class _OpenTiaProject:
    tia: Any
    project: Any
    software_container_type: Any
    plc_software_type: Any
    import_options_type: Any
    file_info_type: Any
    resolver: Any


@dataclass(frozen=True)
class _OpenTiaTarget:
    tia: Any
    project: Any
    plc: Any
    import_options_type: Any
    file_info_type: Any
    resolver: Any


def read_simaticml_fc(xml_path):
    """Validate a SimaticML V18 FC and return its block name."""
    xml_path = Path(xml_path)
    if not xml_path.is_file():
        raise TiaImportError(f"Fișierul XML nu există: {xml_path}")

    try:
        root = ET.parse(str(xml_path)).getroot()
    except ET.ParseError as ex:
        raise TiaImportError(f"XML invalid: {ex}") from ex

    engineering = root.find("Engineering")
    if engineering is None or engineering.get("version") != "V18":
        version = engineering.get("version") if engineering is not None else "absentă"
        raise TiaImportError(
            f"Este necesar SimaticML V18; versiunea din fișier este {version}."
        )

    block = root.find("SW.Blocks.FC")
    if block is None:
        raise TiaImportError("XML-ul nu conține un bloc FC (SW.Blocks.FC).")

    name = block.findtext("AttributeList/Name")
    if not name or not name.strip():
        raise TiaImportError("Blocul FC nu are nume în AttributeList/Name.")
    return name.strip()


_BLOCK_ELEMENTS = {
    "FC": "SW.Blocks.FC",
    "FB": "SW.Blocks.FB",
    "OB1": "SW.Blocks.OB",
    "OB100": "SW.Blocks.OB",
    "DB": "SW.Blocks.GlobalDB",
}
_BLOCK_LABELS = {
    "FC": "FC LAD",
    "FB": "FB LAD",
    "OB1": "OB1 (Program cycle)",
    "OB100": "OB100 (Startup)",
    "DB": "DB global",
}
_FIXED_BLOCK_NUMBERS = {"OB1": 1, "OB100": 100}


def create_empty_block_xml(block_type, block_name, block_number):
    """Build SimaticML V18 for a supported empty block."""
    block_type = block_type.strip().upper()
    if block_type not in _BLOCK_ELEMENTS:
        raise TiaImportError(f"Tip de bloc nesuportat: {block_type}.")

    block_name = block_name.strip()
    if not block_name:
        raise TiaImportError("Numele blocului nu poate fi gol.")

    document = ET.Element("Document")
    ET.SubElement(document, "Engineering", {"version": "V18"})
    block = ET.SubElement(document, _BLOCK_ELEMENTS[block_type], {"ID": "0"})
    attributes = ET.SubElement(block, "AttributeList")
    interface = ET.SubElement(attributes, "Interface")
    sections = ET.SubElement(
        interface,
        "Sections",
        {"xmlns": "http://www.siemens.com/automation/Openness/SW/Interface/v5"},
    )
    if block_type == "FC":
        interface_sections = ("Input", "Output", "InOut", "Temp", "Constant")
    elif block_type == "FB":
        interface_sections = (
            "Input", "Output", "InOut", "Static", "Temp", "Constant"
        )
    elif block_type == "OB1":
        interface_sections = ("Temp", "Constant")
    elif block_type == "OB100":
        interface_sections = ("Input", "Temp", "Constant")
    else:
        interface_sections = ("Static",)
    for section_name in interface_sections:
        ET.SubElement(sections, "Section", {"Name": section_name})
    if block_type == "FC":
        return_section = ET.SubElement(sections, "Section", {"Name": "Return"})
        ET.SubElement(return_section, "Member", {"Name": "Ret_Val", "Datatype": "Void"})
    ET.SubElement(attributes, "MemoryLayout").text = "Optimized"
    ET.SubElement(attributes, "Name").text = block_name
    ET.SubElement(attributes, "Namespace")
    ET.SubElement(attributes, "Number").text = str(block_number)
    ET.SubElement(attributes, "ProgrammingLanguage").text = (
        "DB" if block_type == "DB" else "LAD"
    )
    if block_type in ("OB1", "OB100"):
        ET.SubElement(attributes, "SecondaryType").text = (
            "ProgramCycle" if block_type == "OB1" else "Startup"
        )
    if block_type != "DB":
        ET.SubElement(attributes, "SetENOAutomatically").text = "false"

    objects = ET.SubElement(block, "ObjectList")

    def add_text_object(parent, object_id, composition, text=""):
        text_object = ET.SubElement(
            parent,
            "MultilingualText",
            {"ID": str(object_id), "CompositionName": composition},
        )
        text_objects = ET.SubElement(text_object, "ObjectList")
        text_item = ET.SubElement(
            text_objects,
            "MultilingualTextItem",
            {"ID": str(object_id + 1), "CompositionName": "Items"},
        )
        text_attributes = ET.SubElement(text_item, "AttributeList")
        ET.SubElement(text_attributes, "Culture").text = "en-US"
        ET.SubElement(text_attributes, "Text").text = text

    add_text_object(objects, 1, "Comment")
    if block_type == "DB":
        add_text_object(objects, 3, "Title")

    ET.indent(document, space="  ")
    return ET.tostring(document, encoding="utf-8", xml_declaration=True).decode("utf-8")


def create_empty_lad_fc_xml(block_name, block_number):
    """Build a SimaticML V18 document for an empty LAD FC."""
    return create_empty_block_xml("FC", block_name, block_number)


def _find_tia_directory(configured_path):
    candidates = []
    if configured_path:
        candidates.append(Path(configured_path))
    for variable in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
        root = os.environ.get(variable)
        if root:
            candidates.append(Path(root) / "Siemens" / "Automation" / "Portal V18")

    for candidate in candidates:
        api_dll = candidate / "PublicAPI" / "V18" / "Siemens.Engineering.dll"
        dependency_dir = candidate / "Bin" / "PublicAPI"
        if api_dll.is_file() and dependency_dir.is_dir():
            return candidate

    paths = "\n".join(f"  {path}" for path in candidates) or "  (niciuna configurată)"
    raise TiaImportError(
        "Nu am găsit Siemens.Engineering.dll pentru TIA Portal V18. "
        "Verifică instalarea Openness sau folosește --tia-dir.\n"
        f"Căi verificate:\n{paths}"
    )


def _load_openness(tia_directory):
    try:
        from pythonnet import load

        load("netfx")
        import clr
        from System import AppDomain, ResolveEventHandler
        from System.Reflection import Assembly, AssemblyName
    except ImportError as ex:
        raise TiaImportError(
            "Lipsește pythonnet. Instalează dependența opțională cu:\n"
            "  python -m pip install -r requirements-tia-openness.txt"
        ) from ex

    dependency_dir = tia_directory / "Bin" / "PublicAPI"

    def resolve_assembly(_sender, args):
        dependency = dependency_dir / f"{AssemblyName(args.Name).Name}.dll"
        return Assembly.LoadFrom(str(dependency)) if dependency.is_file() else None

    resolver = ResolveEventHandler(resolve_assembly)
    AppDomain.CurrentDomain.AssemblyResolve += resolver
    clr.AddReference(str(tia_directory / "PublicAPI" / "V18" / "Siemens.Engineering.dll"))

    from Siemens.Engineering import ImportOptions, TiaPortal
    from Siemens.Engineering.HW.Features import SoftwareContainer
    from Siemens.Engineering.SW import PlcSoftware
    from System.IO import FileInfo

    return TiaPortal, ImportOptions, SoftwareContainer, PlcSoftware, FileInfo, resolver


def _implementation(obj):
    return getattr(obj, "__implementation__", obj)


def _nested_device_items(items):
    for item in items:
        yield item
        yield from _nested_device_items(item.DeviceItems)


def _plc_software_candidates(project, software_container_type, plc_software_type):
    for device in project.Devices:
        for item in _nested_device_items(device.DeviceItems):
            container = item.GetService[software_container_type]()
            if container is None:
                continue
            software = _implementation(container.Software)
            if isinstance(software, plc_software_type):
                yield software, str(device.Name)


def _find_plc_software(project, plc_name, software_container_type, plc_software_type):
    candidates = list(
        _plc_software_candidates(project, software_container_type, plc_software_type)
    )
    matches = [
        software for software, device_name in candidates
        if plc_name in (str(software.Name), device_name)
    ]

    if not matches:
        available = sorted({str(software.Name) for software, _ in candidates})
        raise TiaImportError(
            f"Nu am găsit PLC-ul „{plc_name}” în proiect. "
            f"PLC-uri disponibile: {', '.join(available) or 'niciunul'}."
        )
    if len(matches) > 1:
        raise TiaImportError(
            f"Mai multe PLC-uri se potrivesc cu „{plc_name}”; folosește numele exact al PLC-ului."
        )
    return matches[0]


def _select_project(projects, project_selector):
    projects = list(projects)
    if project_selector:
        matches = [
            project for project in projects
            if str(project.Name) == project_selector
            or str(project.Path.FullName) == project_selector
        ]
    else:
        matches = projects

    if len(matches) == 1:
        return matches[0]
    if not matches:
        opened = ", ".join(str(project.Name) for project in projects) or "niciunul"
        raise TiaImportError(
            f"Proiectul „{project_selector}” nu este deschis în TIA. "
            f"Proiecte deschise: {opened}."
        )
    raise TiaImportError(
        "Sunt mai multe proiecte deschise în TIA. Specifică --project cu numele "
        "proiectului din arbore."
    )


def _attach_single_open_tia(tia_portal_type):
    processes = list(tia_portal_type.GetProcesses())
    if len(processes) != 1:
        process_ids = ", ".join(str(process.Id) for process in processes) or "niciunul"
        raise TiaImportError(
            "Este necesară exact o instanță TIA Portal V18 deschisă. "
            f"Instanțe detectate (PID): {process_ids}."
        )
    return processes[0].Attach()


def _open_tia_project(project_selector, tia_directory):
    tia_directory = _find_tia_directory(tia_directory)
    (tia_portal_type, import_options_type, software_container_type,
     plc_software_type, file_info_type, resolver) = _load_openness(tia_directory)
    tia = _attach_single_open_tia(tia_portal_type)
    project = _select_project(tia.Projects, project_selector)
    return _OpenTiaProject(
        tia,
        project,
        software_container_type,
        plc_software_type,
        import_options_type,
        file_info_type,
        resolver,
    )
def _open_tia_target(plc_name, project_selector, tia_directory):
    context = _open_tia_project(project_selector, tia_directory)
    plc = _find_plc_software(
        context.project,
        plc_name,
        context.software_container_type,
        context.plc_software_type,
    )
    return _OpenTiaTarget(
        context.tia,
        context.project,
        plc,
        context.import_options_type,
        context.file_info_type,
        context.resolver,
    )


def _block_runtime_type_name(block):
    block_type = getattr(block, "BlockType", None)
    if block_type is not None:
        return str(block_type)
    get_type = getattr(block, "GetType", None)
    if callable(get_type):
        return str(get_type().Name)
    return type(block).__name__


def create_empty_block_in_open_tia(block_type, block_name, plc_name="PLC_1",
                                   project_selector=None, tia_directory=None):
    """Create an empty supported block in the selected open TIA PLC."""
    block_type = block_type.strip().upper()
    if block_type not in _BLOCK_ELEMENTS:
        raise TiaImportError(f"Tip de bloc nesuportat: {block_type}.")
    block_name = block_name.strip()
    if not block_name:
        raise TiaImportError("Numele blocului nu poate fi gol.")

    target = _open_tia_target(
        plc_name, project_selector, tia_directory
    )

    blocks = target.plc.BlockGroup.Blocks
    if blocks.Find(block_name) is not None:
        raise TiaImportError(
            f"Blocul „{block_name}” există deja în PLC-ul „{plc_name}”; "
            "nu îl voi suprascrie."
        )
    block_number = _FIXED_BLOCK_NUMBERS.get(block_type)
    if block_number is not None:
        number_owner = next(
            (
                block for block in blocks
                if _block_runtime_type_name(block) == "OB"
                and int(block.Number) == block_number
            ),
            None,
        )
        if number_owner is not None:
            raise TiaImportError(
                f"OB{block_number} există deja în PLC-ul „{plc_name}” "
                f"sub numele „{number_owner.Name}”; nu îl voi suprascrie."
            )
    else:
        used_numbers = {int(block.Number) for block in blocks}
        block_number = max(used_numbers, default=0) + 1
    if block_number > 65535:
        raise TiaImportError("Nu mai există numere disponibile pentru un bloc PLC.")

    with tempfile.TemporaryDirectory(prefix="tia_empty_block_") as temp_dir:
        xml_path = Path(temp_dir) / "empty_block.xml"
        xml_path.write_text(
            create_empty_block_xml(block_type, block_name, block_number),
            encoding="utf-8",
        )
        imported_blocks = blocks.Import(
            target.file_info_type(str(xml_path.resolve())),
            getattr(target.import_options_type, "None"),
        )

    imported_names = [str(block.Name) for block in imported_blocks]
    if block_name not in imported_names:
        raise TiaImportError(
            "TIA nu a confirmat crearea blocului așteptat. "
            f"Blocuri raportate: {', '.join(imported_names) or 'niciunul'}."
        )
    return target.project.Name, target.plc.Name, imported_names


def create_lad_fc_in_open_tia(block_name, plc_name="PLC_1", project_selector=None,
                              tia_directory=None):
    """Create a new, empty LAD FC in the selected PLC of the open TIA project."""
    return create_empty_block_in_open_tia(
        "FC", block_name, plc_name, project_selector, tia_directory
    )


def list_plcs_in_open_tia(project_selector=None, tia_directory=None):
    """Return unique PLC software names from the selected open project."""
    context = _open_tia_project(project_selector, tia_directory)
    plc_devices = {}
    for software, device_name in _plc_software_candidates(
        context.project,
        context.software_container_type,
        context.plc_software_type,
    ):
        name = str(software.Name)
        if name in plc_devices and plc_devices[name] != device_name:
            raise TiaImportError(
                f"Mai multe PLC-uri au numele „{name}”; redenumește-le în proiect "
                "înainte de a le selecta din listă."
            )
        plc_devices[name] = device_name
    return context.project.Name, sorted(plc_devices)


def list_blocks_in_open_tia(plc_name="PLC_1", project_selector=None, tia_directory=None):
    """Return block names, numbers, and languages from the selected PLC."""
    target = _open_tia_target(
        plc_name, project_selector, tia_directory
    )
    blocks = sorted(
        [
            (
                str(block.Name),
                int(block.Number),
                str(block.ProgrammingLanguage),
            )
            for block in target.plc.BlockGroup.Blocks
        ],
        key=lambda block: block[1],
    )
    return target.project.Name, target.plc.Name, blocks


def delete_block_from_open_tia(block_name, plc_name="PLC_1", project_selector=None,
                               tia_directory=None):
    """Delete one named PLC block from the selected open TIA project."""
    block_name = block_name.strip()
    if not block_name:
        raise TiaImportError("Selectează un bloc înainte de ștergere.")

    target = _open_tia_target(
        plc_name, project_selector, tia_directory
    )
    blocks = target.plc.BlockGroup.Blocks
    block = blocks.Find(block_name)
    if block is None:
        raise TiaImportError(
            f"Blocul „{block_name}” nu există în PLC-ul „{plc_name}”."
        )

    block.Delete()
    if blocks.Find(block_name) is not None:
        raise TiaImportError(
            f"TIA Portal nu a confirmat ștergerea blocului „{block_name}”."
        )
    return target.project.Name, target.plc.Name, block_name


def import_into_open_tia(xml_path, plc_name="PLC_1", project_selector=None,
                         tia_directory=None, overwrite=False):
    block_name = read_simaticml_fc(xml_path)
    target = _open_tia_target(
        plc_name, project_selector, tia_directory
    )

    existing = target.plc.BlockGroup.Blocks.Find(block_name)
    if existing is not None and not overwrite:
        raise TiaImportError(
            f"Blocul „{block_name}” există deja în PLC-ul „{plc_name}”. "
            "Pentru a-l înlocui explicit, rulează din nou cu --overwrite."
        )

    options = (
        target.import_options_type.Override
        if overwrite
        else getattr(target.import_options_type, "None")
    )
    imported_blocks = target.plc.BlockGroup.Blocks.Import(
        target.file_info_type(str(Path(xml_path).resolve())), options
    )
    imported_names = [str(block.Name) for block in imported_blocks]
    if block_name not in imported_names:
        raise TiaImportError(
            "TIA nu a confirmat importul blocului așteptat. "
            f"Blocuri raportate: {', '.join(imported_names) or 'niciunul'}."
        )
    return target.project.Name, target.plc.Name, imported_names


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Creează blocuri PLC goale sau importă un FC SimaticML V18 în TIA Portal."
    )
    parser.add_argument("xml", nargs="?", help="Calea către fișierul SimaticML XML")
    parser.add_argument("--plc", default="PLC_1", help="Numele PLC-ului (implicit: PLC_1)")
    parser.add_argument("--project", help="Numele proiectului deschis sau calea lui completă")
    parser.add_argument("--tia-dir", help="Directorul de instalare TIA Portal V18")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--create-empty-fc", action="store_true",
        help="Creează un bloc FC nou, gol, în limbaj LAD",
    )
    modes.add_argument(
        "--create-empty-block",
        choices=tuple(_BLOCK_ELEMENTS),
        metavar="TYPE",
        help="Creează un bloc nou, gol: FC, FB, OB1, OB100 sau DB",
    )
    modes.add_argument(
        "--list-blocks", action="store_true",
        help=argparse.SUPPRESS,
    )
    modes.add_argument(
        "--list-plcs", action="store_true",
        help=argparse.SUPPRESS,
    )
    modes.add_argument(
        "--delete-block", metavar="NAME",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--name", default="FC_LAD_1",
        help="Numele blocului (implicit: FC_LAD_1)",
    )
    parser.add_argument(
        "--overwrite", action="store_true",
        help="Înlocuiește blocul cu același nume dacă există deja",
    )
    parser.add_argument("--json", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    try:
        if args.list_plcs:
            if args.xml or args.overwrite:
                parser.error("--list-plcs nu acceptă XML sau --overwrite.")
            project_name, plcs = list_plcs_in_open_tia(args.project, args.tia_dir)
            result = {
                "operation": "plcs",
                "project": str(project_name),
                "plcs": [str(name) for name in plcs],
            }
        elif args.list_blocks:
            if args.xml or args.overwrite:
                parser.error("--list-blocks nu acceptă XML sau --overwrite.")
            project_name, plc_name, blocks = list_blocks_in_open_tia(
                args.plc, args.project, args.tia_dir
            )
            result = {
                "operation": "list",
                "project": str(project_name),
                "plc": str(plc_name),
                "blocks": [
                    {"name": name, "number": number, "language": language}
                    for name, number, language in blocks
                ],
            }
        elif args.delete_block is not None:
            if args.xml or args.overwrite:
                parser.error("--delete-block nu acceptă XML sau --overwrite.")
            project_name, plc_name, deleted = delete_block_from_open_tia(
                args.delete_block, args.plc, args.project, args.tia_dir
            )
            result = {
                "operation": "delete",
                "project": str(project_name),
                "plc": str(plc_name),
                "deleted": deleted,
            }
        elif args.create_empty_fc or args.create_empty_block:
            if args.xml:
                parser.error("Nu specifica XML împreună cu o opțiune de creare bloc.")
            if args.overwrite:
                parser.error("--overwrite nu se aplică la crearea unui bloc nou.")
            block_type = args.create_empty_block or "FC"
            project_name, plc_name, imported = create_empty_block_in_open_tia(
                block_type, args.name, args.plc, args.project, args.tia_dir
            )
            result = {
                "operation": "create",
                "block_type": block_type,
                "project": str(project_name),
                "plc": str(plc_name),
                "blocks": imported,
            }
        else:
            if not args.xml:
                parser.error("Specifică un XML sau folosește --create-empty-fc.")
            project_name, plc_name, imported = import_into_open_tia(
                args.xml, args.plc, args.project, args.tia_dir, args.overwrite
            )
            result = {
                "operation": "import",
                "project": str(project_name),
                "plc": str(plc_name),
                "blocks": imported,
            }
    except Exception as ex:
        print(f"OPERAȚIE EȘUATĂ: {ex}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result))
    elif result["operation"] == "plcs":
        print(f"PLC-uri în proiectul „{project_name}”: {', '.join(plcs) or 'niciunul'}")
    elif result["operation"] == "list":
        print(f"Blocuri în proiectul „{project_name}”, PLC „{plc_name}”:")
        for name, number, language in blocks:
            print(f"  {number}: {name} ({language})")
    elif result["operation"] == "delete":
        print(f"Blocul „{deleted}” a fost șters din PLC-ul „{plc_name}”.")
    else:
        if result["operation"] == "create":
            block_label = _BLOCK_LABELS[result["block_type"]]
            print(
                f"Bloc {block_label} creat în proiectul „{project_name}”, "
                f"PLC „{plc_name}”."
            )
        else:
            print(
                f"Bloc importat în proiectul „{project_name}”, PLC „{plc_name}”."
            )
        print(f"Blocuri: {', '.join(imported)}")
        print("Deschide blocul în TIA Portal și compilează-l pentru verificare.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
