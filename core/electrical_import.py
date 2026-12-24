"""Build a LAD circuit from a standard motor start/stop electrical schematic."""

from core.model import Circuit, Component, Wire


def build_motor_start_stop_circuit(overload_tag, stop_tag, start_tag, motor_tag):
    tags = {
        "overload": overload_tag,
        "stop": stop_tag,
        "start": start_tag,
        "motor": motor_tag,
    }
    normalized = {
        name: str(tag).strip().removeprefix("%")
        for name, tag in tags.items()
    }
    if any(not tag for tag in normalized.values()):
        raise ValueError("Toate adresele componentelor trebuie completate.")
    if len(set(normalized.values())) != len(normalized):
        raise ValueError("Fiecare componentă trebuie să aibă o adresă unică.")

    components = [
        Component("rail_left", "RAIL_L", 40, 40),
        Component("overload", "NC", 100, 80, normalized["overload"]),
        Component("stop", "NC", 200, 80, normalized["stop"]),
        Component("branch_start", "JUNCTION", 300, 80),
        Component("start", "NO", 340, 80, normalized["start"]),
        Component("holding", "NO", 340, 160, normalized["motor"]),
        Component("branch_join", "JUNCTION", 440, 80),
        Component("motor", "COIL", 500, 80, normalized["motor"]),
        Component("rail_right", "RAIL_R", 600, 40),
    ]
    wires = [
        Wire(("rail_left", "out"), ("overload", "in")),
        Wire(("overload", "out"), ("stop", "in")),
        Wire(("stop", "out"), ("branch_start", "in")),
        Wire(("branch_start", "out"), ("start", "in")),
        Wire(("branch_start", "out"), ("holding", "in"), points=[(320, 180)]),
        Wire(("start", "out"), ("branch_join", "in")),
        Wire(("holding", "out"), ("branch_join", "in"), points=[(440, 180)]),
        Wire(("branch_join", "out"), ("motor", "in")),
        Wire(("motor", "out"), ("rail_right", "in")),
    ]
    return Circuit(components, wires)
