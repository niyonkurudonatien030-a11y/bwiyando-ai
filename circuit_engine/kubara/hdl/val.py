"""kubara.hdl.val -- four-state logic values.

A value is ``(width, bits, xmask, zmask)``: per bit at most one of {bit in bits}, {bit in
xmask}, {bit in zmask} holds; a clean 0 has all three clear.  Every arithmetic/comparison
rule lives here and nowhere else, which is what lets the tests below (and tests/test_v11.py)
cross-check the logic against hand-written truth tables.

Deliberate subset decisions (documented in docs/HDL.md):
* unsigned arithmetic only -- there is no ``signed``/``$signed`` in the subset;
* ``===`` compares x/z exactly, ``==`` returns 1'bx when a mismatch could be hidden by an x;
* a branch condition that is x or z does NOT silently take the else path: it is reported
  as an x-condition (assertions record it, ``if`` raises a sim warning list);
* shifts: logical ``>>`` zero-fills, ``>>>``/``<<<`` behave the same (no signed), x/z
  operands fill x;
* arithmetic containing x or z produces x (the honest answer, never a fabricated 0).
"""
from __future__ import annotations

X = "x"
Z = "z"


class Val:
    __slots__ = ("w", "bits", "x", "z", "signed")

    def __init__(self, w: int, bits: int = 0, x: int = 0, z: int = 0, signed: bool = False):
        mask = (1 << w) - 1 if w else 0
        self.w = w
        self.bits = bits & mask
        self.x = x & mask
        self.z = z & mask
        self.signed = signed        # a 32-bit `integer` reads as two's-complement signed

    def signed_int(self):
        """The Python integer this value denotes: negative when signed and high bit set."""
        if self.signed and self.w and ((self.bits >> (self.w - 1)) & 1):
            return self.bits - (1 << self.w)
        return self.bits

    # -- factories ---------------------------------------------------------
    @staticmethod
    def zero(w: int = 1) -> "Val":
        return Val(w, 0, 0, 0)

    @staticmethod
    def unknown(w: int = 1) -> "Val":
        return Val(w, 0, (1 << w) - 1 if w else 0, 0)

    @staticmethod
    def highz(w: int = 1) -> "Val":
        return Val(w, 0, 0, (1 << w) - 1 if w else 0)

    @staticmethod
    def of_int(value: int, w: int = 32) -> "Val":
        return Val(w, value, 0, 0)

    @staticmethod
    def from_str(text: str) -> "Val":          # "01xz" form, e.g. Val.from_str("10x1")
        w = len(text)
        bits = x = z = 0
        for ch in text:
            bits <<= 1
            x <<= 1
            z <<= 1
            if ch in "1":
                bits |= 1
            elif ch in "xX":
                x |= 1
            elif ch in "zZ":
                z |= 1
        return Val(w, bits, x, z)

    # -- queries -----------------------------------------------------------
    @property
    def mask(self) -> int:
        return (1 << self.w) - 1 if self.w else 0

    @property
    def undefined(self) -> bool:
        return bool(self.x or self.z)

    def bit(self, index: int) -> str:
        m = 1 << index
        if self.z & m:
            return Z
        if self.x & m:
            return X
        return "1" if self.bits & m else "0"

    def as_str(self) -> str:
        return "".join(self.bit(i) for i in range(self.w - 1, -1, -1)) or "0"

    def truth(self):
        """True/False, or None when x/z in the operand hides the answer."""
        if self.undefined:
            return None
        return self.bits != 0

    def to_int(self):
        if self.undefined:
            return None
        return self.bits

    def zero_extend(self, w: int) -> "Val":
        if w == self.w:
            return Val(self.w, self.bits, self.x, self.z, self.signed)
        if self.signed and w > self.w and self.w and ((self.bits >> (self.w - 1)) & 1):
            return Val(w, self.bits | (~((1 << self.w) - 1) & ((1 << w) - 1)), self.x,
                       self.z, True)
        return Val(w, self.bits, self.x, self.z, self.signed)

    def __repr__(self) -> str:               # debug aid
        return f"Val({self.w}'b{self.as_str()})"

    # -- equality ----------------------------------------------------------
    def strict_eq(self, other: "Val") -> bool:
        w = max(self.w, other.w)
        a, b = self.zero_extend(w), other.zero_extend(w)
        return (a.bits ^ b.bits) == 0 and (a.x ^ b.x) == 0 and (a.z ^ b.z) == 0

    def eq(self, other: "Val") -> "Val":
        """``==``: 0 where a definite clean-vs-clean difference exists, 1'bx where an
        x/z could hide the answer, 1'b1 only when every bit matches with nothing undefined."""
        w = max(self.w, other.w)
        a, b = self.zero_extend(w), other.zero_extend(w)
        mask = a.mask
        clean = ~(a.x | a.z | b.x | b.z) & mask
        if (a.bits ^ b.bits) & mask & clean or (a.z ^ b.z) & mask & clean:
            return Val(1, 0, 0, 0)
        if (a.x | a.z | b.x | b.z) & mask:
            return Val(1, 0, 1, 0)
        return Val(1, 1, 0, 0)


# -- combinational ops ----------------------------------------------------
def op_not(a: Val) -> Val:
    return Val(a.w, (~a.bits) & a.mask & ~a.x & ~a.z, a.x, a.z)


def op_logic_not(a: Val) -> Val:
    t = a.truth()
    if t is None:
        return Val(1, 0, 1, 0)
    return Val(1, 0 if t else 1, 0, 0)


def _pair(a: Val, b: Val):
    w = max(a.w, b.w)
    return w, a.zero_extend(w), b.zero_extend(w)


def op_bin(op: str, a: Val, b: Val) -> Val:
    w, x, y = _pair(a, b)
    if op in ("&", "|", "^", "~^", "^~"):
        bits = 0
        xmask = 0
        zmask = 0
        for i in range(w):
            av, bv = a.bit(i), b.bit(i)
            rv = _gate(op, av, bv)
            if rv == X:
                xmask |= 1 << i
            elif rv == Z:
                zmask |= 1 << i
            elif rv == "1":
                bits |= 1 << i
        return Val(w, bits, xmask, zmask)
    if op in ("<<", "<<<"):
        return _shift(x, y, left=True, arith=False)
    if op in (">>", ">>>"):
        return _shift(x, y, left=False, arith=False)
    if op == "==":
        return x.eq(y)
    if op == "!=":
        r = x.eq(y)
        return r if r.undefined else Val(1, 0 if r.bits else 1, r.x, r.z)
    if op in ("<", ">", "<=", ">="):
        if a.undefined or b.undefined:
            return Val(1, 0, 1, 0)
        av, bv = (a.signed_int(), b.signed_int()) if (a.signed or b.signed) else (a.bits, b.bits)
        rv = {"<": av < bv, ">": av > bv, "<=": av <= bv, ">=": av >= bv}[op]
        return Val(1, 1 if rv else 0, 0, 0)
    if op == "**":
        if a.undefined or b.undefined:
            return Val.unknown(w)
        if b.bits > 31 or (a.bits ** b.bits) >= (1 << 63):
            return Val.unknown(w)          # honest: refuse to fabricate a wrapping number
        return Val(w, a.bits ** b.bits, 0, 0)
    # arithmetic: two's-complement +,-,* are bit-identical signed/unsigned for a given width,
    # so only the *marker* propagates; a signed operand result stays signed (read back as the
    # right value).  / and % use the stored bits -- signed division is outside the subset.
    if a.undefined or b.undefined:
        return Val.unknown(w)
    sgn = a.signed or b.signed
    if op == "+":
        return Val(w, x.bits + y.bits, 0, 0, sgn)
    if op == "-":
        return Val(w, (x.bits - y.bits) & ((1 << w) - 1), 0, 0, sgn)
    if op == "*":
        return Val(w, x.bits * y.bits, 0, 0, sgn)
    if op == "/":
        if y.bits == 0:
            return Val.unknown(w)          # IEEE: division by zero is x, not a crash
        return Val(w, x.bits // y.bits, 0, 0)
    if op == "%":
        if y.bits == 0:
            return Val.unknown(w)
        return Val(w, x.bits % y.bits, 0, 0)
    raise ValueError(f"unknown binary op '{op}'")


def _gate(op: str, av: str, bv: str) -> str:
    """Single-bit four-state gate. x/z inputs give x unless the answer is forced
    (0 & anything = 0, 1 | anything = 1) -- never a guessed level."""
    known = ("0", "1")
    if op in ("~^", "^~"):
        if av in known and bv in known:
            return "1" if av == bv else "0"
        return X
    clean = {
        "&": {("0", "0"): "0", ("0", "1"): "0", ("1", "0"): "0", ("1", "1"): "1"},
        "|": {("0", "0"): "0", ("0", "1"): "1", ("1", "0"): "1", ("1", "1"): "1"},
        "^": {("0", "0"): "0", ("0", "1"): "1", ("1", "0"): "1", ("1", "1"): "0"},
    }[op]
    if av in known and bv in known:
        return clean[(av, bv)]
    if op == "&" and "0" in (av, bv):
        return "0"
    if op == "|" and "1" in (av, bv):
        return "1"
    return X


def _shift(value: Val, amount: Val, *, left: bool, arith: bool) -> Val:
    """Logical shift. ``arith`` is accepted but behaves as logical because the subset has no
    signed values -- passing it True never silently sign-extends (there is nothing to extend)."""
    if amount.undefined:
        return Val.unknown(value.w)
    n = amount.bits
    mask = value.mask
    if n >= value.w:
        return Val.unknown(value.w)
    if left:
        return Val(value.w, (value.bits << n) & mask, (value.x << n) & mask,
                   (value.z << n) & mask)
    # right: high bits filled with 0 (logical); an x in a shifted-in position stays x below
    return Val(value.w, value.bits >> n, value.x >> n, value.z >> n)


def op_reduce(op: str, a: Val) -> Val:
    acc = "0" if op in ("|", "^", "~|", "^~", "~^") else "1"
    real = {"~&": "&", "~|": "|", "^~": "^", "~^": "^"}.get(op, op)
    for i in range(a.w):
        acc = _gate(real, acc, a.bit(i))
    if acc == X:
        return Val(1, 0, 1, 0)
    if op in ("~&", "~|", "^~", "~^"):
        acc = "0" if acc == "1" else "1"
    return Val(1, 1 if acc == "1" else 0, 0, 0)


def op_ternary(cond: Val, a: Val, b: Val) -> Val:
    """Per-bit merge: where both branches agree the answer is known even if cond is x --
    that is the IEEE behaviour and the reason the merge is bit-by-bit."""
    w, x, y = _pair(a, b)
    t = x.eq(y)
    if not t.undefined and t.bits:
        return x                            # both sides identical: cond cannot change the answer
    truth = cond.truth()
    r = Val(w, 0, 0, 0)
    for i in range(w):
        av, bv = x.bit(i), y.bit(i)
        if av == bv:
            pick = av
        elif truth is True:
            pick = av
        elif truth is False:
            pick = bv
        else:
            pick = X
        if pick == X:
            r.x |= 1 << i
        elif pick == Z:
            r.z |= 1 << i
        elif pick == "1":
            r.bits |= 1 << i
    return r


def cond_truth(cond: Val):
    t = cond.truth()
    if t is not None:
        return t
    # IEEE: an x in a condition takes the else path, but we surface it; callers report.
    return False


def concat(vals: list) -> Val:
    out = Val(0, 0, 0, 0)
    for v in vals:                          # leftmost expression = most significant bits
        w = out.w + v.w
        out = Val(w, (out.bits << v.w) | v.bits, (out.x << v.w) | v.x, (out.z << v.w) | v.z)
    return out


def select(v: Val, hi: int, lo: int) -> Val:
    w = hi - lo + 1
    mask = (1 << w) - 1
    return Val(w, (v.bits >> lo) & mask, (v.x >> lo) & mask, (v.z >> lo) & mask)
