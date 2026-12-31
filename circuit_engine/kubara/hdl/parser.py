"""kubara.hdl.parser -- recursive-descent parser for the Verilog subset.

AST nodes are tuples: ``('bin', '+', a, b)``, ``('nb', lhs, rhs)`` ... shapes are listed in this
module and consumed by :mod:`kubara.hdl.sim`; the test-suite parses real sources and asserts the
trees, so there is no drift between this comment and reality.

Accepted subset (the refusal set is everything else, with line numbers):
  module/endmodule  #(parameter NAME = expr, ...)  ports input/output/inout [wire|reg] [w-1:0]
  wire/reg/integer declarations, reg arrays reg [7:0] mem [0:15]
  parameter/localparam, continuous ``assign [#d] lhs = rhs;``
  gate primitives and/or/nand/nor/xor/xnor/not/buf  [out, ins]
  module instantiation: named ``(.p(e))`` and positional connections, ``#(.P(v))`` overrides
  initial / always @(posedge|negedge <sig> [or ...] | *)
  statements: begin/end, blocking ``=``, non-blocking ``<=``, ``#d``, ``@(edge list)``,
  if/else, case/casez with default, for/while/repeat/forever with constant or dynamic bounds,
  wait(expr), task/function definitions and calls, immediate ``assert ... else $error/$warning``
  system tasks: $display $write $monitor $strobe $finish $stop $time $realtime $printtimescale
  expressions: ~ ! & | ^ ^~ ~^ + - * / % << >> < <= > >= == != === !== && || ?: {,} {n{}}
  bit select v[i] and constant-range select v[h:l]; sized literals 8'hFF 4'b01xz 'd25
Deliberately refused (each refusal is one clear message, see docs/HDL.md):
  generate blocks, specify blocks, inout tri-states beyond resolution, `` `include``,
  `` `ifdef``, DPI-C, real numbers, signed arithmetic, named events, fork/join, delays on
  event controls (``#1 @(posedge`` order works; ``@(x = 1)`` does not), variable part
  selects ``x[i+:3]``, string variables, classes.
"""
from __future__ import annotations

import re

from .lexer import HDLError, Tok, TIME_UNIT_FACTORS, tokenize

# literal form: [width] ' [bodh] digits/x/z/underscore
_LIT = re.compile(r"(?:(\d+))?'([bBoOdDhH])([0-9a-fA-FxXzZ?_]+)$")


def parse(text: str, filename: str = "source") -> tuple:
    """``('program', {defines}, module_list, timescale)`` module_list order = source order."""
    parser = _Parser(tokenize(text, filename), filename)
    return parser.program()


class _Parser:
    def __init__(self, tokens: list[Tok], filename: str):
        self.toks = tokens
        self.i = 0
        self.file = filename
        self.defines: dict[str, str] = {}

    # -- token helpers ----------------------------------------------------
    def peek(self, ahead: int = 0) -> Tok:
        return self.toks[min(self.i + ahead, len(self.toks) - 1)]

    def next(self) -> Tok:
        tok = self.toks[self.i]
        self.i += 1
        return tok

    def at(self, kind: str, value=None) -> bool:
        tok = self.peek()
        return tok.kind == kind and (value is None or tok.value == value)

    def eat(self, kind: str, value=None) -> Tok:
        if not self.at(kind, value):
            tok = self.peek()
            raise HDLError(f"{self.file}:{tok.line}: expected "
                           f"{value if value is not None else kind} but found {tok.value!r}",
                           line_no=tok.line)
        return self.next()

    def maybe(self, kind: str, value=None) -> bool:
        if self.at(kind, value):
            self.next()
            return True
        return False

    def err(self, message: str):
        tok = self.peek()
        raise HDLError(f"{self.file}:{tok.line}: {message}", line_no=tok.line)

    # -- program / module -------------------------------------------------
    def program(self) -> tuple:
        modules, timescale = [], None
        while not self.at("eof"):
            tok = self.peek()
            if tok.kind == "dir":
                words = tok.value.split()
                if words[0] == "timescale":
                    timescale = self._timescale(words[1] if len(words) > 1 else "1ns")
                elif words[0] == "define" and len(words) >= 3:
                    self.defines[words[1]] = words[2]
                else:
                    self.err(f"directive `'{words[0]}' outside the accepted subset "
                             "(`timescale and `define NAME value only)")
                self.next()
                continue
            modules.append(self.module())
            timescale = timescale or None
        return ("program", dict(self.defines), modules, timescale)

    def _timescale(self, word: str) -> tuple:
        unit, _, prec = word.partition("/")
        m = re.match(r"(\d+)([a-z]+)$", unit.strip())
        if not m:
            self.err(f"timescale unit '{unit}' must be like 1ns")
        factor = TIME_UNIT_FACTORS.get(m.group(2))
        if factor is None:
            self.err(f"unknown timescale unit '{m.group(2)}'")
        prec_factor = factor
        if prec:
            m2 = re.match(r"(\d+)([a-z]+)$", prec.strip())
            if not m2 or m2.group(2) not in TIME_UNIT_FACTORS:
                self.err(f"timescale precision '{prec}' must be like 1ps")
            prec_factor = TIME_UNIT_FACTORS[m2.group(2)]
        return ("timescale", unit.strip(), factor, prec.strip() or "", prec_factor)

    def module(self) -> tuple:
        self.eat("key", "module")
        name = self.eat("id").value
        if name in self.defines:
            self.err("module name collides with a `define name")
        params = []
        if self.maybe("sym", "#"):
            self.eat("sym", "(")
            while not self.at("sym", ")"):
                self.maybe("key", "parameter")      # keyword may appear once or per-name
                if self.at("id"):
                    pname = self.eat("id").value
                else:
                    self.err("parameter declarations must be `parameter NAME value`")
                value = None
                if self.maybe("sym", "="):
                    value = self.expr()
                params.append((pname, value))
                if not self.maybe("sym", ","):
                    break
            self.eat("sym", ")")
        port_names = []
        if self.at("sym", "("):                     # ANSI header: ports declared here
            self.eat("sym", "(")
            while not self.at("sym", ")"):
                port_names.extend(self.port_decls())
                self.maybe("sym", ",")
            self.eat("sym", ")")
        self.eat("sym", ";")                        # classic header: ports declared in the body
        items = []
        while not self.at("key", "endmodule"):
            items.append(self.module_item())
        self.eat("key", "endmodule")
        if self.maybe("id"):        # endmodule : name optional form
            pass
        return ("module", name, params, port_names, items)

    def port_decls(self) -> list:
        """One ANSI port group: ``input clk, rst`` or ``output reg [7:0] q`` -> list of tuples."""
        direction = self.eat("key").value
        if direction not in ("input", "output", "inout"):
            self.err(f"'{direction}' is not a port direction")
        kind = "wire"
        if self.at("key", "reg"):
            kind = self.next().value
        elif self.at("key", "wire"):
            self.next()
        integer = self.at("key", "integer")
        if integer:
            self.next()
        rng = self.range_if_present()
        if integer and rng is None:
            rng = (("lit", 32, 31, 0, 0), ("lit", 32, 0, 0, 0))
        out = []
        while True:
            name = self.eat("id").value
            out.append(("port", direction, kind, name, rng))
            if self.at("sym", ",") and self.peek(1).kind == "id":
                self.next()
                continue
            break
        return out

    def range_if_present(self):
        if self.maybe("sym", "["):
            hi = self.expr()
            self.eat("sym", ":")
            lo = self.expr()
            self.eat("sym", "]")
            return (hi, lo)
        return None

    # -- module items -------------------------------------------------------
    def module_item(self) -> tuple:
        tok = self.peek()
        if tok.kind == "dir":
            words = tok.value.split()
            if words[0] == "define" and len(words) >= 3:
                self.defines[words[1]] = words[2]
                self.next()
                return ("empty",)
            self.err(f"directive `'{words[0]}' not accepted")
        if tok.kind == "key" and tok.value in ("input", "output", "inout"):
            out = ("ports", self.port_decls())
            self.eat("sym", ";")          # classic body declarations end with ';'
            return out
        if tok.kind == "key" and tok.value in ("wire", "reg", "integer"):
            return self.net_decl()
        if tok.kind == "key" and tok.value in ("parameter", "localparam"):
            self.next()
            decls = []
            while True:
                name = self.eat("id").value
                self.eat("sym", "=")
                value = self.expr()
                decls.append((name, value))
                if not self.maybe("sym", ","):
                    break
            self.eat("sym", ";")
            return ("params", decls)
        if tok.kind == "key" and tok.value == "assign":
            self.next()
            delay = None
            if self.maybe("sym", "#"):
                delay = self.expr()
            lhs = self.lvalue()
            self.eat("sym", "=")
            rhs = self.expr()
            while self.maybe("sym", ","):      # a = b, c = d; chains refused: one per line is clearer
                self.err("one continuous assignment per statement (split the commas)")
            self.eat("sym", ";")
            return ("assign", delay, lhs, rhs)
        if tok.kind == "key" and tok.value in ("and", "or", "nand", "nor", "xor", "xnor",
                                               "not", "buf", "pullup", "pulldown"):
            return self.gate()
        if tok.kind == "key" and tok.value in ("initial", "always"):
            self.next()
            event = None
            if tok.value == "always" and self.at("sym", "@"):
                self.next()                          # consume '@'
                event = self.event_control()
            elif tok.value == "always" and self.at("sym", "#"):
                event = None                      # delay-controlled always: `always #5 clk = ~clk`
            stmt = self.statement()
            return ("always" if tok.value == "always" else "initial", event, stmt)
        if tok.kind == "key" and tok.value == "task":
            return self.task()
        if tok.kind == "key" and tok.value == "function":
            return self.function()
        if tok.kind == "id":
            return self.instance()
        self.err(f"unexpected token {tok.value!r} at module level")

    def net_decl(self) -> tuple:
        """``wire [3:0] a, b;`` / ``reg [7:0] mem [0:15];`` / ``integer i, j;``."""
        kind = self.next().value
        entries = []
        default_rng = None
        while True:
            if kind == "integer":
                entries.append((self.eat("id").value,
                                (("lit", 32, 31, 0, 0), ("lit", 32, 0, 0, 0)), None))
            else:
                rng = self.range_if_present() or default_rng
                default_rng = rng
                name = self.eat("id").value
                dims = None
                if self.at("sym", "["):               # memory: reg [w:0] name [depth-1:0]
                    self.next()
                    hi = self.expr()
                    self.eat("sym", ":")
                    lo = self.expr()
                    self.eat("sym", "]")
                    dims = (hi, lo)
                entries.append((name, rng, dims))
            if not self.maybe("sym", ","):
                break
        self.eat("sym", ";")
        return ("decl", kind, entries)

    def gate(self) -> tuple:
        gtype = self.next().value
        delay = None
        if self.maybe("sym", "#"):
            delay = self.expr()
        name = None
        if self.peek().kind == "id":            # a bare id before '(' can only be the gate name
            name = self.next().value
        self.eat("sym", "(")
        args = []
        while not self.at("sym", ")"):
            args.append(self.expr())
            if not self.maybe("sym", ","):
                break
        self.eat("sym", ")")
        self.eat("sym", ";")
        if gtype in ("pullup", "pulldown"):
            if len(args) != 1:
                self.err(f"gate '{gtype}' takes exactly one pin")
        elif gtype in ("not", "buf") and len(args) < 2:
            self.err(f"gate '{gtype}' needs at least 2 pins")
        elif gtype not in ("not", "buf") and len(args) < 3:
            self.err(f"gate '{gtype}' needs an output and at least two input pins")
        return ("gate", gtype, name, delay, args)

    def instance(self) -> tuple:
        mod = self.eat("id").value
        overrides, delay = [], None
        if self.maybe("sym", "#"):
            self.eat("sym", "(")
            while not self.at("sym", ")"):
                if self.maybe("sym", "."):
                    pname = self.eat("id").value
                    self.eat("sym", "(")
                    value = self.expr()
                    self.eat("sym", ")")
                    overrides.append((pname, value))
                else:                                    # positional override
                    overrides.append((None, self.expr()))
                if not self.maybe("sym", ","):
                    break
            self.eat("sym", ")")
        name = self.eat("id").value        # instance name
        self.eat("sym", "(")
        conns = []
        while not self.at("sym", ")"):
            if self.maybe("sym", "."):
                if self.at("sym", "*"):
                    self.next()
                    conns.append(("auto",))
                    break
                formal = self.eat("id").value
                self.eat("sym", "(")
                actual = self.lvalue_expr()
                self.eat("sym", ")")
                conns.append(("named", formal, actual))
            else:
                conns.append(("pos", self.lvalue_expr()))
            if not self.maybe("sym", ","):
                break
        self.eat("sym", ")")
        self.eat("sym", ";")
        return ("inst", mod, name, overrides, conns)

    def lvalue_expr(self) -> tuple:
        """Port actuals: plain names, hierarchical paths, or a constant expression
        (``.en(1'b1)``); selects of buses are refused until there is a masked-driver need."""
        tok = self.peek()
        if tok.kind == "num":
            return ("expr", self.expr())
        if tok.kind == "id" and self.peek(1).kind == "sym" and self.peek(1).value == "(":
            return ("expr", self.expr())        # function call actual, evaluated as a constant drive
        return self.reference()

    # -- tasks and functions (classic declaration style) ---------------------
    def task(self) -> tuple:
        self.eat("key", "task")
        name = self.eat("id").value
        args = []
        if self.at("sym", "("):                    # ANSI task header: task t(input a, input [3:0] b);
            self.next()
            while not self.at("sym", ")"):
                if self.at("key", "output") or self.at("key", "inout"):
                    self.err("task output/inout arguments are outside the subset; "
                             "return results through module ports or globals")
                args.extend((pp[3], pp[4]) for pp in self.port_decls())
                self.maybe("sym", ",")
            self.eat("sym", ")")
        self.eat("sym", ";")
        locals_ = []
        while True:
            if self.at("key", "input"):
                self.next()
                integer = False
                if self.at("key", "integer"):
                    integer = True
                    self.next()
                elif self.at("key", "reg") or self.at("key", "wire"):
                    self.next()
                rng = self.range_if_present()
                if integer and rng is None:
                    rng = (("lit", 32, 31, 0, 0), ("lit", 32, 0, 0, 0))
                while True:
                    args.append((self.eat("id").value, rng))
                    if not self.maybe("sym", ","):
                        break
                self.eat("sym", ";")
                continue
            if self.at("key", "integer") or self.at("key", "reg") or self.at("key", "wire"):
                locals_.append(self.net_decl())
                continue
            break
        body = ("empty",) if self.at("key", "endtask") else self.statement()
        self.eat("key", "endtask")
        return ("task", name, args, locals_, body)

    def function(self) -> tuple:
        self.eat("key", "function")
        typed_integer = False
        if self.at("key", "integer"):            # function integer f;  -> 32-bit return
            self.next()
            typed_integer = True
        elif self.at("key", "reg"):
            self.next()
        rng = None
        if not typed_integer:
            rng = self.range_if_present()
        if rng is None:
            rng = (("lit", 32, 31, 0, 0), ("lit", 32, 0, 0, 0)) if typed_integer \
                else (("lit", 32, 0, 0, 0), ("lit", 32, 0, 0, 0))
        name = self.eat("id").value
        args = []
        if self.at("sym", "("):                    # ANSI function header
            self.next()
            while not self.at("sym", ")"):
                if self.at("key", "output") or self.at("key", "inout"):
                    self.err("function arguments are input-only in this subset")
                args.extend((pp[3], pp[4]) for pp in self.port_decls())
                self.maybe("sym", ",")
            self.eat("sym", ")")
        self.eat("sym", ";")
        locals_, stmts = [], []
        while True:
            if self.at("key", "input"):
                self.next()
                integer = False
                if self.at("key", "integer"):
                    integer = True
                    self.next()
                elif self.at("key", "reg") or self.at("key", "wire"):
                    self.next()
                rnga = self.range_if_present()
                if integer and rnga is None:
                    rnga = (("lit", 32, 31, 0, 0), ("lit", 32, 0, 0, 0))
                while True:
                    args.append((self.eat("id").value, rnga))
                    if not self.maybe("sym", ","):
                        break
                self.eat("sym", ";")
                continue
            if self.at("key", "integer") or self.at("key", "reg") or self.at("key", "wire"):
                locals_.append(self.net_decl())
                continue
            if self.at("key", "endfunction"):
                break
            stmts.append(self.statement())
        self.eat("key", "endfunction")
        return ("function", name, rng, args, locals_, ("seq", stmts))


    # -- statements -----------------------------------------------------------
    def statement(self) -> tuple:
        tok = self.peek()
        if tok.kind == "sym" and tok.value == ";":
            self.next()
            return ("empty",)
        if tok.kind == "key" and tok.value == "begin":
            self.next()
            label = None
            if self.maybe("sym", ":"):
                label = self.eat("id").value
            stmts = []
            while not self.at("key", "end"):
                stmts.append(self.statement())
            self.eat("key", "end")
            return ("seq", stmts, label)
        if tok.kind == "key" and tok.value == "if":
            self.next()
            self.eat("sym", "(")
            cond = self.expr()
            self.eat("sym", ")")
            then = self.statement()
            els = None
            if self.maybe("key", "else"):
                els = self.statement()
            return ("if", cond, then, els)
        if tok.kind == "key" and tok.value in ("case", "casez"):
            self.next()
            self.eat("sym", "(")
            scrut = self.expr()
            self.eat("sym", ")")
            items, default = [], None
            while not self.at("key", "endcase"):
                if self.at("key", "default"):
                    self.next()
                    if self.maybe("sym", ":"):
                        pass
                    default = self.statement()
                    continue
                patterns = [self.expr()]
                while self.maybe("sym", ","):
                    patterns.append(self.expr())
                self.eat("sym", ":")
                items.append((patterns, self.statement()))
            self.eat("key", "endcase")
            return ("case", scrut, items, default, tok.value == "casez")
        if tok.kind == "key" and tok.value == "for":
            self.next()
            self.eat("sym", "(")
            init = self.simple_stmt() if not self.at("sym", ";") else ("empty",)
            self.eat("sym", ";")
            cond = self.expr() if not self.at("sym", ";") else ("lit", 1, 1, 0, 0)
            self.eat("sym", ";")
            step = self.simple_stmt() if not self.at("sym", ")") else ("empty",)
            self.eat("sym", ")")
            return ("for", init, cond, step, self.statement())
        if tok.kind == "key" and tok.value == "while":
            self.next()
            self.eat("sym", "(")
            cond = self.expr()
            self.eat("sym", ")")
            return ("while", cond, self.statement())
        if tok.kind == "key" and tok.value == "repeat":
            self.next()
            self.eat("sym", "(")
            count = self.expr()
            self.eat("sym", ")")
            return ("repeat", count, self.statement())
        if tok.kind == "key" and tok.value == "forever":
            self.next()
            return ("forever", self.statement())
        if tok.kind == "key" and tok.value == "wait":
            self.next()
            self.eat("sym", "(")
            cond = self.expr()
            self.eat("sym", ")")
            self.eat("sym", ";")
            return ("wait", cond)
        if tok.kind == "sym" and tok.value == "@":
            self.next()
            event = self.event_control()
            body = ("empty",)
            if self.maybe("sym", ";"):
                body = ("empty",)
            else:
                body = self.statement()          # @(negedge clk) run = 1;
            return ("event", event, body)
        if tok.kind == "sym" and tok.value == "#":
            self.next()
            delay = self.expr()
            if self.at("sym", ";") or self.at("key", "end"):
                self.maybe("sym", ";")
                return ("delay", delay, ("empty",))
            return ("delay", delay, self.statement())
        if tok.kind == "key" and tok.value == "assert":
            self.next()
            self.eat("sym", "(")
            cond = self.expr()
            self.eat("sym", ")")
            severity, message = "error", None
            if self.maybe("key", "else"):
                call = self.system_call(require=("error", "warning", "fatal", "assertkill"))
                severity = {"error": "error", "warning": "warning", "fatal": "fatal",
                            "assertkill": "error"}[call[1][1:]]
                message = call          # sim renders it through the $display formatter
            self.eat("sym", ";")
            return ("assert", cond, severity, message)
        if tok.kind == "dir" and tok.value.split(" ")[0] == "ifdef":
            self.err("`ifdef is not accepted; keep sources single-file")
        if tok.kind == "sym" and tok.value == "{":        # LHS concatenation
            parts = self.lvalue_concat_tail()
            if self.maybe("sym", "="):
                rhs = self.expr()
                self.eat("sym", ";")
                return ("block", ("lc", parts), rhs)
            if self.maybe("sym", "<="):
                rhs = self.expr()
                self.eat("sym", ";")
                return ("nb", ("lc", parts), rhs)
            self.err("concatenation on the left of a statement needs = or <=")
        if tok.kind == "id":
            if self.peek(1).kind == "sym" and self.peek(1).value == ".":
                lv = self.reference()                 # hierarchical write: tb.u1.x = 1
                if self.maybe("sym", "="):
                    rhs = self.expr()
                    self.eat("sym", ";")
                    return ("block", lv, rhs)
                if self.maybe("sym", "<="):
                    rhs = self.expr()
                    self.eat("sym", ";")
                    return ("nb", lv, rhs)
                self.err("hierarchical reference must be an assignment")
            name = self.next().value
            if self.at("sym", "("):                  # task call with arguments
                self.next()
                args = []
                while not self.at("sym", ")"):
                    args.append(self.expr())
                    if not self.maybe("sym", ","):
                        break
                self.eat("sym", ")")
                self.eat("sym", ";")
                return ("taskcall", name, args)
            # otherwise it is an lvalue (name + optional bit/range/mem select)
            lv = self.lvalue_tail(name)
            if self.maybe("sym", "="):
                rhs = self.expr()
                self.eat("sym", ";")
                return ("block", lv, rhs)
            if self.maybe("sym", "<="):
                rhs = self.expr()
                self.eat("sym", ";")
                return ("nb", lv, rhs)
            self.eat("sym", ";")                      # legacy zero-arg task call: `send;`
            return ("taskcall", name, [])
        if tok.kind == "sys":
            call = self.system_call()
            self.eat("sym", ";")
            return call
        if tok.kind == "key" and tok.value in ("integer", "reg", "wire"):
            return self.net_decl()
        self.err(f"unexpected token {tok.value!r} where a statement was expected")

    def simple_stmt(self) -> tuple:
        """`for (...)` init/step: a blocking assignment, or `integer i = expr` init."""
        if self.at("key", "integer") or self.at("key", "reg") or self.at("key", "wire"):
            kind = self.next().value
            name = self.eat("id").value
            rng = self.range_if_present()
            if not self.maybe("sym", "="):
                self.err("loop variable must be initialised in the for header")
            value = self.expr()
            return ("initvar", kind, name, rng, value)
        lv = self.lvalue()
        self.eat("sym", "=")
        rhs = self.expr()
        return ("block", lv, rhs)

    def event_control(self) -> tuple:
        if self.maybe("sym", "*"):
            return ("sensitive", "*")
        if self.at("key", "posedge") or self.at("key", "negedge"):
            edges = []
            while True:
                edge = self.next().value
                sig = self.expr()
                edges.append((edge, sig))
                if self.at("key", "or") or self.at("sym", ","):
                    self.next()
                    continue
                break
            return ("sensitive", tuple(edges))
        self.eat("sym", "(")
        if self.maybe("sym", "*"):
            self.eat("sym", ")")
            return ("sensitive", "*")
        edges = []
        while not self.at("sym", ")"):
            if self.at("key", "posedge") or self.at("key", "negedge"):
                edge = self.next().value
                edges.append((edge, self.expr()))
            else:
                edges.append(("level", self.expr()))
            if self.at("key", "or") or self.at("sym", ","):
                self.next()
                continue
            break
        self.eat("sym", ")")
        return ("sensitive", tuple(edges))

    def system_call(self, require=None) -> tuple:
        tok = self.eat("sys")
        name = tok.value
        args = []
        if name in ("$finish", "$stop") and not self.at("sym", "("):
            return ("call", name, [])
        self.eat("sym", "(")
        while not self.at("sym", ")"):
            args.append(self.expr())
            if not self.maybe("sym", ","):
                break
        self.eat("sym", ")")
        short = name[1:]
        if require and short not in require:
            raise HDLError(f"{self.file}:{tok.line}: ${short} not accepted here "
                           f"(accepted: {', '.join('$' + r for r in require)})", line_no=tok.line)
        return ("call", name, args)

    def lvalue(self) -> tuple:
        if self.at("sym", "{"):                 # assign {a, b} = …
            return ("lc", self.lvalue_concat_tail())
        return self.reference()

    def lvalue_concat_tail(self) -> list:
        self.eat("sym", "{")
        parts = []
        while not self.at("sym", "}"):
            parts.append(self.lvalue())
            if not self.maybe("sym", ","):
                break
        self.eat("sym", "}")
        return parts

    def reference(self) -> tuple:
        """``name``, ``name[3]``, ``name[3:0]`` or ``inst.child.q[1]`` -> var/hvar + selects."""
        names = [self.eat("id").value]
        while self.at("sym", ".") and self.peek(1).kind == "id":
            self.next()
            names.append(self.next().value)
        if len(names) == 1:
            return self.lvalue_tail(names[0])
        node = ("hvar", tuple(names))
        while self.at("sym", "["):
            self.next()
            hi = self.expr()
            if self.maybe("sym", ":"):
                lo = self.expr()
                self.eat("sym", "]")
                node = ("range", node, hi, lo)
            else:
                self.eat("sym", "]")
                node = ("sel", node, hi)
        return node

    def lvalue_tail(self, name: str) -> tuple:
        node = ("var", name)
        while self.at("sym", "["):
            self.next()
            hi = self.expr()
            if self.maybe("sym", ":"):
                lo = self.expr()
                self.eat("sym", "]")
                node = ("range", node, hi, lo)
            else:
                self.eat("sym", "]")
                node = ("sel", node, hi)
        return node

    def primary_tail(self, name: str) -> tuple:
        return self.lvalue_tail(name)

    # -- expressions ----------------------------------------------------------
    def expr(self) -> tuple:
        return self.ternary()

    def ternary(self) -> tuple:
        cond = self.binary(0)
        if self.maybe("sym", "?"):
            a = self.expr()
            self.eat("sym", ":")
            b = self.expr()
            return ("tern", cond, a, b)
        return cond

    _LEVELS = (
        ("||",),
        ("&&",),
        ("|", "~^", "^~"),
        ("^",),
        ("&",),
        ("==", "!=", "===", "!=="),
        ("<", "<=", ">", ">="),
        ("<<", ">>", "<<<", ">>>"),
        ("+", "-"),
        ("*", "/", "%"),
    )

    def binary(self, level: int) -> tuple:
        if level >= len(self._LEVELS):
            return self.unary()
        left = self.binary(level + 1)
        while True:
            tok = self.peek()
            if tok.kind == "sym" and tok.value in self._LEVELS[level]:
                self.next()
                right = self.binary(level + 1)
                left = ("bin", tok.value, left, right)
                continue
            return left

    def unary(self) -> tuple:
        tok = self.peek()
        if tok.kind == "sym" and tok.value in ("~", "!", "&", "|", "^", "~&", "|~", "+", "-"):
            self.next()
            return ("un", tok.value, self.unary())
        if tok.kind == "sym" and tok.value in ("^~", "~^"):
            self.next()
            return ("un", "~^", self.unary())
        return self.primary()

    def primary(self) -> tuple:
        tok = self.next()
        if tok.kind == "num":
            return _literal(tok.value, tok.line)
        if tok.kind == "str":
            text = tok.value.replace("\\n", "\n").replace("\\t", "\t")
            return ("strlit", text)
        if tok.kind == "id":
            if tok.value in self.defines:
                return self._define_tok(tok.value)
            if self.at("sym", ".") and self.peek(1).kind == "id":
                names = [tok.value]                    # hierarchical read (id already consumed)
                while self.at("sym", ".") and self.peek(1).kind == "id":
                    self.next()
                    names.append(self.next().value)
                node = ("hvar", tuple(names))
                while self.at("sym", "["):
                    self.next()
                    hi = self.expr()
                    if self.maybe("sym", ":"):
                        lo = self.expr()
                        self.eat("sym", "]")
                        node = ("range", node, hi, lo)
                    else:
                        self.eat("sym", "]")
                        node = ("sel", node, hi)
                return node
            if self.at("sym", "("):                   # user function call
                self.next()
                args = []
                while not self.at("sym", ")"):
                    args.append(self.expr())
                    if not self.maybe("sym", ","):
                        break
                self.eat("sym", ")")
                return ("fncall", tok.value, args)
            node = ("var", tok.value)
            return self.lvalue_tail(node[1])
        if tok.kind == "sys" and tok.value in ("$time", "$realtime"):
            return ("call", tok.value, [])
        if tok.kind == "sys" and tok.value == "$printtimescale":
            return ("call", "$printtimescale", [])
        if tok.kind == "sym" and tok.value == "?":
            return ("lit", 1, 0, 0, 1)          # 1-bit wildcard == z for casez masks
        if tok.kind == "sym" and tok.value == "(":
            e = self.expr()
            self.eat("sym", ")")
            return e
        if tok.kind == "sym" and tok.value == "{":
            items = []
            while not self.at("sym", "}"):
                first = self.expr()
                if self.at("sym", "{"):        # replication: the expression was the count
                    self.next()
                    inner = self.expr()
                    self.eat("sym", "}")
                    items.append(("repl", first, inner))
                else:
                    items.append(first)
                if not self.maybe("sym", ","):
                    break
            self.eat("sym", "}")
            return ("concat", items)
        self.i -= 1
        self.err(f"unexpected token {tok.value!r} in expression")

    def _define_tok(self, name: str) -> tuple:
        raw = self.defines[name]
        self.next()
        return _literal(raw, self.peek().line)


def _literal(raw: str, line: int) -> tuple:
    """Convert a numeric token to ``('lit', width, bits, xmask, zmask)``.

    Unsized plain constants are 32-bit (the same width every tool assumes); unsized sized
    forms (``'b1010``) keep exactly the digit count. A sized literal whose digits need more
    bits than its declared width *refuses* instead of truncating -- IEEE truncates, but a
    hidden truncation is the sort of silent change this project's rules outlaw.
    """
    text = raw.replace("_", "")
    m = _LIT.match(text)
    if not m:
        if text.isdigit():
            value = int(text)
            if value >= 1 << 32:
                raise HDLError(f"unsized constant {raw} at line {line} exceeds 32 bits; "
                               "give it an explicit width", line_no=line)
            return ("lit", 32, value, 0, 0)
        raise HDLError(f"malformed numeric literal '{raw}' at line {line}", line_no=line)
    width_s, base_s, digits = m.group(1), m.group(2).lower(), m.group(3)
    radix = {"b": 2, "o": 8, "d": 10, "h": 16}[base_s]
    if radix == 10:
        if any(ch in "xXzZ" for ch in digits):
            raise HDLError(f"decimal literal at line {line} cannot contain x/z", line_no=line)
        value = int(digits)
        width = int(width_s) if width_s else 32
        if value >= 1 << width:
            raise HDLError(f"{width}-bit decimal literal '{raw}' at line {line} does not fit",
                           line_no=line)
        return ("lit", width, value, 0, 0)
    dw = _digit_width(radix)
    bits = xmask = zmask = 0
    for ch in digits:
        digit, x, z = _digit_bits(ch, radix, line)
        bits = (bits << dw) | digit
        xmask = (xmask << dw) | (x * ((1 << dw) - 1))
        zmask = (zmask << dw) | (z * ((1 << dw) - 1))
    used = len(digits) * dw
    width = int(width_s) if width_s else used
    if bits >> width or xmask >> width or zmask >> width:
        raise HDLError(f"literal '{raw}' at line {line} needs {used} bits but is sized {width}",
                       line_no=line)
    mask = (1 << width) - 1
    return ("lit", width, bits & mask, xmask & mask, zmask & mask)


def _digit_width(radix: int) -> int:
    return {2: 1, 8: 3, 16: 4}[radix]


def _digit_bits(ch: str, radix: int, line: int) -> tuple:
    if ch in "xX":
        return (0, 1, 0)
    if ch in "zZ?":                    # '?' is Verilog's z: casez treats it as don't-care
        return (0, 0, 1)
    value = int(ch, 16)
    if value >= radix:
        raise HDLError(f"digit '{ch}' invalid for base-{radix} literal at line {line}",
                       line_no=line)
    return (value, 0, 0)
