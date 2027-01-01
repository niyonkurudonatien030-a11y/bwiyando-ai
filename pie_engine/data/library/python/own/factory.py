class Resistor:
    unit = "ohm"


class Capacitor:
    unit = "farad"


PARTS = {"R": Resistor, "C": Capacitor}


def make(kind):
    if kind not in PARTS:
        raise ValueError(f"unknown part {kind!r}")
    return PARTS[kind]()


for kind in "RC":
    part = make(kind)
    print(type(part).__name__, part.unit)
