
import csv
import json

COMPONENTS_PATH = "/home/bolcaflorinrares/Documents/repo/PLC-Sim/core/library/components.json"
CSV_FILE = "/home/bolcaflorinrares/Documents/repo/PLC-Sim/core/library/component_types.csv"
IMG_SOURCE = "/home/bolcaflorinrares/Documents/repo/PLC-Sim/core/library/resources/"

def load_components() -> dict:
    csv_to_json()
    file = open(COMPONENTS_PATH, "r")
    components = json.load(file)
    return components
        

def csv_to_json(filepath=CSV_FILE):
  huge_dict = {}

  with open(filepath, mode="r", encoding="utf-8-sig") as f:
    reader = csv.reader(f)
    next(reader, None)  # sare peste rândul de header

    for splitted in reader:
      if not splitted:
        continue

      raw_params = splitted[17].strip() if len(splitted) > 17 else ""

      huge_dict[splitted[0].strip()] = {
          "label": splitted[1].strip(),
          "group": splitted[2].strip(),
          "kind": splitted[3].strip(),
          "logic": splitted[4].strip(),
          "w": int(splitted[5].strip()),
          "h": int(splitted[6].strip()),
          "mark": splitted[7].strip(),
          "title": splitted[8].strip(),
          "actuator": splitted[9].strip(),
          "momentary": splitted[10].strip().lower() == "true",
          "has_tag": splitted[11].strip().lower() == "true",
          "default_tag": splitted[12].strip(),
          "fmt": splitted[13].strip(),
          "op": splitted[14].strip(),
          "inputs": [
              (p.split(":")[0], int(p.split(":")[1]))
              for p in splitted[15].strip().split(";")
              if p
          ],
          "outputs": [
              (p.split(":")[0], int(p.split(":")[1]))
              for p in splitted[16].strip().split(";")
              if p
          ],
          "params": json.loads(raw_params) if raw_params else {},
      }
    with open(COMPONENTS_PATH, mode="w", encoding="utf-8") as f:
            json.dump(huge_dict, f, indent=4, ensure_ascii=False)
    

  return huge_dict