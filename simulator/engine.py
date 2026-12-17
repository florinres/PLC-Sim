"""Motorul de simulare LAD (fără UI). Rulează "scan-uri" ca un PLC:
rungurile se evaluează de sus în jos, iar în fiecare rung componentele de la stânga la dreapta.
Comportamentul vine din spec["logic"] (vezi core/library.py), nu din numele tipului."""
import re
from collections import defaultdict

from core.library import COMPONENT_TYPES

_TIME_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(ms|s|m|h|d)", re.I)
_UNITS = {"ms": 0.001, "s": 1.0, "m": 60.0, "h": 3600.0, "d": 86400.0}

CONTACT_LOGIC = ("no", "nc", "p", "n")
COIL_LOGIC = ("coil", "coil_n", "set", "reset", "coil_p", "coil_n_trig", "toggle")
_CMP = {"==": lambda a, b: a == b, "<>": lambda a, b: a != b, ">": lambda a, b: a > b,
        ">=": lambda a, b: a >= b, "<": lambda a, b: a < b, "<=": lambda a, b: a <= b}
SUPPORTED_LOGIC = {
    "", "rail_l", "rail_r", "junction", "no", "nc", "p", "n", "not", "coil", "coil_n", "set", "reset",
    "coil_p", "coil_n_trig", "toggle", "sr", "rs", "ton", "tof", "tp", "tonr",
    "ctu", "ctd", "ctud", "cmp", "math", "sel", "scale", "norm_x", "scale_x",
    "convert", "and", "or", "xor", "nand", "nor", "xnor", "pwr_24v", "pwr_12v",
    "pwr_5v", "pwr_3v3", "gnd", "ret", "call",
}


def _div(a, b):
    if b == 0:
        raise ZeroDivisionError
    return int(a / b) if isinstance(a, int) and isinstance(b, int) else a / b  # întregi: trunchiere spre zero


_MATH = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b,
         "/": _div, "move": lambda a, b: a, "shl": lambda a, b: int(a) << int(b),
         "shr": lambda a, b: int(a) >> int(b), "and_w": lambda a, b: int(a) & int(b),
         "or_w": lambda a, b: int(a) | int(b)}


def _clamp(value, low, high):
    return min(max(value, low), high)


def parse_time(text):
    """'T#5s', 'T#1m30s', 'T#500ms', '2s500ms' -> secunde. Un număr simplu = milisecunde."""
    t = re.sub(r"^\s*(T|TIME)#", "", str(text), flags=re.I)
    parts = _TIME_RE.findall(t)
    if parts:
        return sum(float(v) * _UNITS[u.lower()] for v, u in parts)
    try:
        return float(t) / 1000.0
    except ValueError:
        return 0.0


def _num(text):
    """Număr dacă textul e un literal numeric, altfel None."""
    raw = str(text).strip()
    base_match = re.fullmatch(r"(2|8|16)#([0-9a-f]+)", raw, flags=re.I)
    if base_match:
        return int(base_match.group(2), int(base_match.group(1)))
    if re.fullmatch(r"0x[0-9a-f]+", raw, flags=re.I):
        return int(raw, 16)
    try:
        f = float(raw)
    except ValueError:
        return None
    return int(f) if f.is_integer() else f


def parse_value(text, like=None):
    s = str(text).strip().lower()
    if s in ("true", "on"):
        return True
    if s in ("false", "off"):
        return False
    n = _num(s)
    if n is None:
        return like if like is not None else 0
    return bool(n) if isinstance(like, bool) else n


class Engine:
    def __init__(self, circuit):
        self.circuit = circuit
        self.comps = {c.id: c for c in circuit.components}
        self.incoming = defaultdict(list)  # (id, port) -> [(id_sursă, port_sursă), ...]
        for w in circuit.wires:
            self.incoming[tuple(w.dst)].append(tuple(w.src))
        self.order = self._compute_order()
        self._initial, self.driven = self._discover()
        self.reset()

    # ---------- pregătire ----------
    def _compute_order(self):
        parent = {c: c for c in self.comps}

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        succ, indeg = defaultdict(set), {c: 0 for c in self.comps}
        for w in self.circuit.wires:
            s, d = w.src[0], w.dst[0]
            if s not in self.comps or d not in self.comps:
                continue
            parent[find(s)] = find(d)
            if d not in succ[s]:
                succ[s].add(d)
                indeg[d] += 1
        groups = defaultdict(list)
        for c in self.comps:
            groups[find(c)].append(c)

        key = lambda c: (self.comps[c].x, self.comps[c].y)
        order = []
        # rungurile (grupuri conectate) de sus în jos; în rung, ordine topologică stânga -> dreapta
        for members in sorted(groups.values(), key=lambda g: (min(self.comps[c].y for c in g),
                                                              min(self.comps[c].x for c in g))):
            ready = sorted([c for c in members if indeg[c] == 0], key=key)
            done = []
            while ready:
                c = ready.pop(0)
                done.append(c)
                for d in sorted(succ[c], key=key):
                    indeg[d] -= 1
                    if indeg[d] == 0:
                        ready.append(d)
                        ready.sort(key=key)
            seen = set(done)
            done += sorted([c for c in members if c not in seen], key=key)  # fallback pentru bucle
            order += done
        return order

    def _discover(self):
        """Găsește toate variabilele folosite și care dintre ele sunt comandate de circuit."""
        init, driven = {}, set()
        for c in self.comps.values():
            lg, tag = COMPONENT_TYPES[c.type]["logic"], c.tag.strip()
            if lg in CONTACT_LOGIC and tag:
                init.setdefault(tag, False)
            elif (lg in COIL_LOGIC or lg in ("sr", "rs")) and tag:
                init.setdefault(tag, False)
                driven.add(tag)
            elif lg in ("ton", "tof", "tp", "tonr") and tag:
                init[f"{tag}.Q"], init[f"{tag}.ET"] = False, 0
                driven |= {f"{tag}.Q", f"{tag}.ET"}
            elif lg in ("ctu", "ctd", "ctud") and tag:
                init[f"{tag}.Q"], init[f"{tag}.CV"] = False, 0
                driven |= {f"{tag}.Q", f"{tag}.CV"}
                if lg == "ctud":
                    init[f"{tag}.QU"], init[f"{tag}.QD"] = False, False
                    driven |= {f"{tag}.QU", f"{tag}.QD"}
        for c in self.comps.values():
            if COMPONENT_TYPES[c.type]["logic"] in (
                "cmp", "math", "sel", "scale", "norm_x", "scale_x", "convert"
            ):
                for k, v in c.params.items():
                    v = str(v).strip()
                    if v and _num(v) is None:
                        init.setdefault(v, 0)
                        if k == "OUT":
                            driven.add(v)
        return init, driven

    def reset(self):
        self.vars = dict(self._initial)
        self.state, self.signals, self.active = {}, {}, {}
        self.time, self.scans = 0.0, 0
        self.scan(0.0)  # stare inițială vizibilă (șinele alimentate)
        self.time, self.scans = 0.0, 0

    # ---------- acces la variabile ----------
    def variable_names(self):
        return sorted(self.vars)

    def is_driven(self, name):
        return name in self.driven

    def set_var(self, name, text):
        if name in self.vars:
            self.vars[name] = parse_value(text, self.vars[name])

    def set_bool(self, tag, value):
        """Setează o intrare booleană (nu una comandată de circuit). True dacă s-a schimbat ceva."""
        if tag in self.vars and tag not in self.driven and isinstance(self.vars[tag], bool):
            changed = self.vars[tag] != bool(value)
            self.vars[tag] = bool(value)
            return changed
        return False

    def toggle(self, tag):
        return tag in self.vars and self.set_bool(tag, not self.vars[tag])

    def _operand(self, text):
        s = str(text).strip()
        n = _num(s)
        if n is not None:
            return n
        v = self.vars.get(s, 0)
        return int(v) if isinstance(v, bool) else v

    # ---------- scan ----------
    def _power(self, cid, port, sig):
        return any(sig.get(s, self.signals.get(s, False)) for s in self.incoming.get((cid, port), ()))

    def scan(self, dt):
        self.time += dt
        self.scans += 1
        sig = {}
        for cid in self.order:
            self._eval(self.comps[cid], sig, dt)
        self.signals = sig

    def _eval(self, c, sig, dt):
        spec = COMPONENT_TYPES[c.type]
        lg, cid, tag, params = spec["logic"], c.id, c.tag.strip(), c.params
        power = lambda port="in": self._power(cid, port, sig)
        out = act = False

        if lg not in SUPPORTED_LOGIC:
            raise ValueError(f"Logică de componentă necunoscută: {lg} ({c.type})")

        if lg == "rail_l":
            out = act = True
        elif lg == "rail_r":
            act = power()
        elif lg in ("pwr_24v", "pwr_12v", "pwr_5v", "pwr_3v3"):
            out = act = True
        elif lg == "gnd":
            act = power()
        elif lg == "junction":
            out = act = power()
        elif lg in CONTACT_LOGIC:
            bit = bool(self.vars.get(tag, False))
            prev = self.state.get(cid, False)
            ok = {"no": bit, "nc": not bit, "p": bit and not prev, "n": prev and not bit}[lg]
            self.state[cid] = bit
            out = act = power() and ok
        elif lg == "not":
            out = act = not power()
        elif lg in COIL_LOGIC:
            p = power()
            if tag:
                if lg == "coil":
                    self.vars[tag] = p
                elif lg == "coil_n":
                    self.vars[tag] = not p
                elif lg == "set" and p:
                    self.vars[tag] = True
                elif lg == "reset" and p:
                    self.vars[tag] = False
                elif lg == "coil_p":
                    prev = self.state.get(cid, False)
                    self.vars[tag] = p and not prev
                    self.state[cid] = p
                elif lg == "coil_n_trig":
                    prev = self.state.get(cid, False)
                    self.vars[tag] = prev and not p
                    self.state[cid] = p
                elif lg == "toggle":
                    prev = self.state.get(cid, False)
                    if power("R"):
                        self.vars[tag] = False
                    elif p and not prev:
                        self.vars[tag] = not bool(self.vars.get(tag, False))
                    self.state[cid] = p
            if lg in ("coil_p", "coil_n_trig"):
                out = act = bool(self.vars.get(tag, False))
            elif lg == "toggle":
                out = act = bool(self.vars.get(tag, False))
            else:
                out = act = p
        elif lg in ("sr", "rs"):
            q = bool(self.vars.get(tag, False)) if tag else self.state.get(cid, False)
            if lg == "sr":   # set dominant
                q = power("S1") or (q and not power("R"))
            else:            # reset dominant
                q = (not power("R1")) and (power("S") or q)
            if tag:
                self.vars[tag] = q
            else:
                self.state[cid] = q
            out = act = q
        elif lg in ("ton", "tof", "tp", "tonr"):
            st = self.state.setdefault(cid, {"et": 0.0, "q": False, "prev": False})
            pt, p = parse_time(params.get("PT", "0")), power("IN")
            if lg == "tonr":
                if power("R"):
                    st["et"], st["q"] = 0.0, False
                elif p:
                    st["et"] = min(st["et"] + dt, pt)
                    st["q"] = st["et"] >= pt
            elif lg == "ton":
                if p:
                    st["et"] = min(st["et"] + dt, pt)
                    st["q"] = st["et"] >= pt
                else:
                    st["et"], st["q"] = 0.0, False
            elif lg == "tof":
                if p:
                    st["q"], st["et"] = True, 0.0
                elif st["q"]:
                    st["et"] = min(st["et"] + dt, pt)
                    if st["et"] >= pt:
                        st["q"] = False
            else:  # tp: impuls de durată fixă, pornit de frontul pozitiv
                if p and not st["prev"] and not st["q"]:
                    st["q"], st["et"] = True, 0.0
                if st["q"]:
                    st["et"] = min(st["et"] + dt, pt)
                    if st["et"] >= pt:
                        st["q"] = False
                elif not p:
                    st["et"] = 0.0
                st["prev"] = p
            out = act = st["q"]
            if tag:
                self.vars[f"{tag}.Q"], self.vars[f"{tag}.ET"] = st["q"], int(st["et"] * 1000)
        elif lg == "ctu":
            st = self.state.setdefault(cid, {"cv": 0, "prev": False})
            cu = power("CU")
            if power("R"):
                st["cv"] = 0
            elif cu and not st["prev"]:
                st["cv"] = min(st["cv"] + 1, 32767)
            st["prev"] = cu
            out = act = st["cv"] >= self._operand(params.get("PV", "0"))
            if tag:
                self.vars[f"{tag}.Q"], self.vars[f"{tag}.CV"] = out, st["cv"]
        elif lg == "ctd":
            st = self.state.setdefault(cid, {"cv": 0, "prev": False})
            cd = power("CD")
            if power("LD"):
                st["cv"] = self._operand(params.get("PV", "0"))
            elif cd and not st["prev"]:
                st["cv"] = max(st["cv"] - 1, -32768)
            st["prev"] = cd
            out = act = st["cv"] <= 0
            if tag:
                self.vars[f"{tag}.Q"], self.vars[f"{tag}.CV"] = out, st["cv"]
        elif lg == "ctud":
            st = self.state.setdefault(cid, {"cv": 0, "prev_up": False, "prev_down": False})
            cu, cd = power("CU"), power("CD")
            if power("R"):
                st["cv"] = 0
            elif power("LD"):
                st["cv"] = self._operand(params.get("PV", "0"))
            else:
                if cu and not st["prev_up"]:
                    st["cv"] = min(st["cv"] + 1, 32767)
                if cd and not st["prev_down"]:
                    st["cv"] = max(st["cv"] - 1, -32768)
            st["prev_up"], st["prev_down"] = cu, cd
            pv = self._operand(params.get("PV", "0"))
            qu, qd = st["cv"] >= pv, st["cv"] <= 0
            out = act = qu or qd
            if tag:
                self.vars[f"{tag}.Q"] = out
                self.vars[f"{tag}.CV"] = st["cv"]
                self.vars[f"{tag}.QU"], self.vars[f"{tag}.QD"] = qu, qd
        elif lg == "cmp":
            if spec["op"] in ("in_range", "out_range"):
                value = self._operand(params.get("VAL", params.get("IN", "0")))
                low, high = self._operand(params.get("MIN", "0")), self._operand(params.get("MAX", "0"))
                inside = low <= value <= high
                result = inside if spec["op"] == "in_range" else not inside
            else:
                a, b = self._operand(params.get("A", "0")), self._operand(params.get("B", "0"))
                result = _CMP[spec["op"]](a, b)
            out = act = power("IN") and result
        elif lg == "math":
            out = act = power("EN")
            if out:
                op = spec["op"]
                a = self._operand(params.get("IN1", params.get("IN", params.get("OUT", "0"))))
                b = self._operand(params.get("IN2", "0"))
                try:
                    if op == "mod":
                        res = int(a) % int(b)
                    elif op == "inc":
                        res = a + 1
                    elif op == "dec":
                        res = a - 1
                    elif op == "abs":
                        res = abs(a)
                    elif op == "min":
                        res = min(a, b)
                    elif op == "max":
                        res = max(a, b)
                    elif op in ("limit", "clamp"):
                        res = _clamp(a, self._operand(params.get("MIN", "0")),
                                     self._operand(params.get("MAX", "0")))
                    elif op == "sqrt":
                        if a < 0:
                            raise ValueError("Radical negativ")
                        res = a ** 0.5
                    elif op == "pow":
                        res = a ** b
                    elif op == "round":
                        res = round(a)
                    elif op == "avg":
                        values = [self._operand(params.get(f"IN{index}", "0")) for index in range(1, 4)]
                        res = sum(values) / len(values)
                    elif op == "add3":
                        res = sum(self._operand(params.get(f"IN{index}", "0")) for index in range(1, 4))
                    elif op == "min3":
                        res = min(self._operand(params.get(f"IN{index}", "0")) for index in range(1, 4))
                    elif op == "max3":
                        res = max(self._operand(params.get(f"IN{index}", "0")) for index in range(1, 4))
                    elif op in _MATH:
                        res = _MATH[op](a, b)
                    else:
                        raise ValueError(f"Operație matematică necunoscută: {op}")
                except (ZeroDivisionError, OverflowError, TypeError, ValueError):
                    out = act = False
                else:
                    dest = str(params.get("OUT", "")).strip()
                    if dest and _num(dest) is None:
                        self.vars[dest] = round(res, 6) if isinstance(res, float) else res
        elif lg == "sel":
            out = act = power("EN")
            if out:
                selected = self._operand(params.get("IN1" if power("G") else "IN0", "0"))
                dest = str(params.get("OUT", "")).strip()
                if dest and _num(dest) is None:
                    self.vars[dest] = selected
        elif lg in ("scale", "norm_x", "scale_x"):
            out = act = power("EN")
            if out:
                value = self._operand(params.get("IN", "0"))
                low, high = self._operand(params.get("MIN", "0")), self._operand(params.get("MAX", "0"))
                if lg == "scale":
                    res = low + (value / 27648) * (high - low)
                elif lg == "norm_x":
                    res = (value - low) / (high - low) if high != low else 0
                else:
                    res = low + value * (high - low)
                dest = str(params.get("OUT", "")).strip()
                if dest and _num(dest) is None:
                    self.vars[dest] = round(res, 6)
        elif lg == "convert":
            out = act = power("EN")
            if out:
                value = self._operand(params.get("IN", "0"))
                res = int(value) if isinstance(value, int) else float(value)
                dest = str(params.get("OUT", "")).strip()
                if dest and _num(dest) is None:
                    self.vars[dest] = res
        elif lg in ("and", "or", "xor", "nand", "nor", "xnor"):
            input_names = [name for name, _ in spec["inputs"] if name.startswith("IN")]
            values = [power(name) for name in input_names]
            if len(values) == 2:
                p1, p2 = values
                result = {"and": p1 and p2, "or": p1 or p2, "xor": p1 != p2,
                          "nand": not (p1 and p2), "nor": not (p1 or p2),
                          "xnor": p1 == p2}[lg]
            else:
                result = {"and": all(values), "or": any(values), "xor": sum(values) % 2 == 1,
                          "nand": not all(values), "nor": not any(values),
                          "xnor": sum(values) % 2 == 0}[lg]
            out = act = result
        elif lg == "ret":
            out = act = False
        elif lg == "call":
            out = act = power("EN")
        elif lg == "":
            out = act = False

        for name, _ in spec["outputs"]:
            sig[(cid, name)] = bool(out)
        self.active[cid] = bool(act)

    # ---------- text de stare pentru UI ----------
    def status_text(self, cid):
        c = self.comps[cid]
        lg, tag = COMPONENT_TYPES[c.type]["logic"], c.tag.strip()
        if lg in CONTACT_LOGIC + COIL_LOGIC + ("sr", "rs"):
            return "1" if self.vars.get(tag) else "0"
        st = self.state.get(cid)
        if lg in ("ton", "tof", "tp", "tonr") and st:
            return f"ET {int(st['et'] * 1000)} ms"
        if lg in ("ctu", "ctd", "ctud") and st:
            return f"CV {st['cv']}"
        if lg in ("math", "sel", "scale", "norm_x", "scale_x", "convert"):
            dest = str(c.params.get("OUT", "")).strip()
            return f"= {self.vars[dest]}" if dest in self.vars else ""
        if lg == "cmp":
            return "1" if self.active.get(cid) else "0"
        if lg in ("and", "or", "xor", "nand", "nor", "xnor"):
            return "1" if self.active.get(cid) else "0"
        return ""

    def trace_text(self, cid):
        """Describe the current component state and the signals on its ports."""
        c = self.comps[cid]
        spec = COMPONENT_TYPES[c.type]
        lines = [spec["label"], f"ID: {cid}",
                 f"Stare: {'activă' if self.active.get(cid, False) else 'inactivă'}"]

        tag = c.tag.strip()
        if tag:
            related_vars = [
                name for name in sorted(self.vars)
                if name == tag or name.startswith(f"{tag}.")
            ]
            if related_vars:
                values = ", ".join(
                    f"{name}={int(self.vars[name]) if isinstance(self.vars[name], bool) else self.vars[name]}"
                    for name in related_vars
                )
                lines.append(f"Variabile: {values}")

        if spec["inputs"]:
            lines.append("Intrări:")
            for port, _ in spec["inputs"]:
                sources = self.incoming.get((cid, port), ())
                source_values = [
                    (source, bool(self.signals.get(source, False)))
                    for source in sources
                ]
                value = any(signal for _, signal in source_values)
                details = ", ".join(
                    f"{source[0]}.{source[1]}={int(signal)}"
                    for source, signal in source_values
                ) or "neconectat"
                lines.append(f"  {port}={int(value)} ({details})")

        if spec["outputs"]:
            lines.append("Ieșiri:")
            lines.extend(
                f"  {port}={int(self.signals.get((cid, port), False))}"
                for port, _ in spec["outputs"]
            )

        detail = self.status_text(cid)
        if detail:
            lines.append(f"Detaliu: {detail}")
        return "\n".join(lines)
