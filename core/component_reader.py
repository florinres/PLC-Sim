import csv
import json
from core.component_class import ComponentClass

COMPONENTS_PATH = "/home/bolcaflorinrares/Documents/repo/PLC-Sim/core/library/components.json"
CSV_FILE = "/home/bolcaflorinrares/Documents/repo/PLC-Sim/core/library/component_types.csv"
IMG_SOURCE = "/home/bolcaflorinrares/Documents/repo/PLC-Sim/core/library/resources/"

runtime_component_list = []


def load_components() -> dict:
    csv_to_json()
    with open(COMPONENTS_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


def csv_to_json(filepath=CSV_FILE):
    huge_dict = {}
    runtime_component_list.clear()

    with open(filepath, mode="r", encoding="utf-8-sig") as f:
        reader = csv.reader(f)

        for splitted in reader:
            if not splitted:
                continue

            raw_params = splitted[17].strip() if len(splitted) > 17 else ""

            key = splitted[0].strip()
            label = splitted[1].strip()
            group = splitted[2].strip()
            kind = splitted[3].strip()
            logic = splitted[4].strip()
            w = int(splitted[5].strip())
            h = int(splitted[6].strip())
            mark = splitted[7].strip()
            title = splitted[8].strip()
            actuator = splitted[9].strip()
            momentary = splitted[10].strip().lower() == "true"
            has_tag = splitted[11].strip().lower() == "true"
            default_tag = splitted[12].strip()
            fmt = splitted[13].strip()
            op = splitted[14].strip()

            inputs = [
                (p.split(":")[0], int(p.split(":")[1]))
                for p in splitted[15].strip().split(";")
                if p
            ]

            outputs = [
                (p.split(":")[0], int(p.split(":")[1]))
                for p in splitted[16].strip().split(";")
                if p
            ]

            params = json.loads(raw_params) if raw_params else {}

            huge_dict[key] = {
                "label": label,
                "group": group,
                "kind": kind,
                "logic": logic,
                "w": w,
                "h": h,
                "mark": mark,
                "title": title,
                "actuator": actuator,
                "momentary": momentary,
                "has_tag": has_tag,
                "default_tag": default_tag,
                "fmt": fmt,
                "op": op,
                "inputs": inputs,
                "outputs": outputs,
                "params": params,
            }

            a = ComponentClass(
                label, group, kind, logic, w, h, mark, title, actuator,
                momentary, has_tag, default_tag, fmt, op, inputs, outputs, params
            )
            runtime_component_list.append(a)

    with open(COMPONENTS_PATH, mode="w", encoding="utf-8") as f:
        json.dump(huge_dict, f, indent=4, ensure_ascii=False)

    return huge_dict