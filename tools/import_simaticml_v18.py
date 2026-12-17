"""Import a PLC-Sim V18 FC XML into an already-open TIA Portal project."""
import argparse
import os
from pathlib import Path
import sys
from xml.etree import ElementTree as ET


class TiaImportError(RuntimeError):
    """Raised when the XML or the selected TIA project cannot be imported safely."""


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

    def resolve_assembly(sender, args):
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


def _find_plc_software(project, plc_name, software_container_type, plc_software_type):
    matches = []
    for device in project.Devices:
        for item in _nested_device_items(device.DeviceItems):
            container = item.GetService[software_container_type]()
            if container is None:
                continue
            software = _implementation(container.Software)
            if not isinstance(software, plc_software_type):
                continue
            if plc_name in (str(software.Name), str(device.Name)):
                matches.append(software)

    if not matches:
        available = []
        for device in project.Devices:
            for item in _nested_device_items(device.DeviceItems):
                container = item.GetService[software_container_type]()
                if container is not None:
                    software = _implementation(container.Software)
                    if isinstance(software, plc_software_type):
                        available.append(str(software.Name))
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


def import_into_open_tia(xml_path, plc_name="PLC_1", project_selector=None,
                         tia_directory=None, overwrite=False):
    block_name = read_simaticml_fc(xml_path)
    tia_directory = _find_tia_directory(tia_directory)
    (tia_portal_type, import_options_type, software_container_type,
     plc_software_type, file_info_type, resolver) = _load_openness(tia_directory)

    processes = list(tia_portal_type.GetProcesses())
    if len(processes) != 1:
        process_ids = ", ".join(str(process.Id) for process in processes) or "niciunul"
        raise TiaImportError(
            "Este necesară exact o instanță TIA Portal V18 deschisă. "
            f"Instanțe detectate (PID): {process_ids}."
        )

    tia = processes[0].Attach()
    project = _select_project(tia.Projects, project_selector)
    plc = _find_plc_software(
        project, plc_name, software_container_type, plc_software_type
    )

    existing = plc.BlockGroup.Blocks.Find(block_name)
    if existing is not None and not overwrite:
        raise TiaImportError(
            f"Blocul „{block_name}” există deja în PLC-ul „{plc_name}”. "
            "Pentru a-l înlocui explicit, rulează din nou cu --overwrite."
        )

    options = (
        import_options_type.Override
        if overwrite
        else getattr(import_options_type, "None")
    )
    imported_blocks = plc.BlockGroup.Blocks.Import(
        file_info_type(str(Path(xml_path).resolve())), options
    )
    imported_names = [str(block.Name) for block in imported_blocks]
    if block_name not in imported_names:
        raise TiaImportError(
            "TIA nu a confirmat importul blocului așteptat. "
            f"Blocuri raportate: {', '.join(imported_names) or 'niciunul'}."
        )
    return project.Name, plc.Name, imported_names


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Importă un FC SimaticML V18 în proiectul TIA Portal deja deschis."
    )
    parser.add_argument("xml", help="Calea către fișierul SimaticML XML")
    parser.add_argument("--plc", default="PLC_1", help="Numele PLC-ului (implicit: PLC_1)")
    parser.add_argument("--project", help="Numele proiectului deschis sau calea lui completă")
    parser.add_argument("--tia-dir", help="Directorul de instalare TIA Portal V18")
    parser.add_argument(
        "--overwrite", action="store_true",
        help="Înlocuiește blocul cu același nume dacă există deja",
    )
    args = parser.parse_args(argv)

    try:
        project_name, plc_name, imported = import_into_open_tia(
            args.xml, args.plc, args.project, args.tia_dir, args.overwrite
        )
    except Exception as ex:
        print(f"IMPORT EȘUAT: {ex}", file=sys.stderr)
        return 1

    print(f"Import reușit în proiectul „{project_name}”, PLC „{plc_name}”.")
    print(f"Blocuri importate: {', '.join(imported)}")
    print("Deschide blocul în TIA Portal și compilează-l pentru verificare.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
