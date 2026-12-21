from collections import defaultdict

from core.library import COMPONENT_TYPES


def duplicate_output_tags(circuit):
    """Return tags assigned to more than one component that writes a value."""
    drivers_by_tag = defaultdict(list)
    for component in circuit.components:
        tag = component.tag.strip()
        if not tag:
            continue

        spec = COMPONENT_TYPES[component.type]
        is_output = spec["kind"] in ("coil", "load")
        is_stateful_block = spec["kind"] == "box" and spec.get("has_tag", False)
        if is_output or is_stateful_block:
            drivers_by_tag[tag].append(component.id)

    return {
        tag: component_ids
        for tag, component_ids in drivers_by_tag.items()
        if len(component_ids) > 1
    }
