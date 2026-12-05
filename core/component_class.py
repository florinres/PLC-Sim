
import string

class ComponentClass:
    label = string
    group = string
    kind = string
    logic = string
    w = int
    h = string
    mark = string
    title = string
    acuator = string
    momentary = bool
    has_tag = bool
    defaulg_Tag = string
    fmt = string
    op = string
    inputs = list
    outputs = list
    params = dict

    def __init__(self, label, group, kind, logic, w, h, mark, title, acuator, momentary, has_tag, default_tag, fmt, op, inputs, outputs, params) -> None:
        self.label = label
        self.group = group
        self.kind = kind
        self.logic = logic
        self.w = w
        self.h = h
        self.mark = mark
        self.title = title
        self.acuator = acuator
        self.momentary = momentary
        self.has_tag = has_tag
        self.default_tag = default_tag
        self.fmt = fmt
        self.op = op
        self.inputs = inputs
        self.outputs = outputs
        self.params = params

