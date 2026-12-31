"""Convert a SIMPLE Python program to C++: numbers, text, if, while, for-range, functions, print.
Anything else is refused by name, never guessed."""
import ast


class Unsupported(ValueError):
    pass


_OPS = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Mod: "%", ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<",
        ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.And: "&&", ast.Or: "||"}


def _expr(n):
    if isinstance(n, ast.Constant):
        if isinstance(n.value, bool):
            return "true" if n.value else "false"
        if isinstance(n.value, str):
            out = "".join({'"': '\\"', "\\": "\\\\", "\n": "\\n", "\t": "\\t"}.get(c, c) for c in n.value)
            if any(ord(c) < 32 for c in out):
                raise Unsupported("control characters in text")
            return f'std::string("{out}")'
        if isinstance(n.value, (int, float)):
            return repr(n.value)
    if isinstance(n, ast.Name):
        return n.id
    if isinstance(n, ast.BinOp):
        if isinstance(n.op, ast.Div):
            return f"(static_cast<double>({_expr(n.left)}) / {_expr(n.right)})"
        if type(n.op) in _OPS:
            return f"({_expr(n.left)} {_OPS[type(n.op)]} {_expr(n.right)})"
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.Not)):
        return ("-" if isinstance(n.op, ast.USub) else "!") + f"({_expr(n.operand)})"
    if isinstance(n, ast.Compare) and len(n.ops) == 1 and type(n.ops[0]) in _OPS:
        return f"({_expr(n.left)} {_OPS[type(n.ops[0])]} {_expr(n.comparators[0])})"
    if isinstance(n, ast.BoolOp):
        return "(" + f" {_OPS[type(n.op)]} ".join(map(_expr, n.values)) + ")"
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and not n.keywords and n.func.id not in ("print", "input", "range", "len"):
        return f"{n.func.id}({', '.join(map(_expr, n.args))})"
    raise Unsupported("the expression " + ast.unparse(n))


def _body(statements, declared, depth):
    pad, out = "    " * depth, []
    for s in statements:
        if isinstance(s, ast.Expr) and isinstance(s.value, ast.Call) and getattr(s.value.func, "id", "") == "print" and not s.value.keywords:
            parts = ' << " " << '.join(map(_expr, s.value.args))
            out.append(f"{pad}std::cout << {parts + ' << ' if parts else ''}'\\n';")
        elif isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant):
            continue
        elif isinstance(s, ast.Expr):
            out.append(f"{pad}{_expr(s.value)};")
        elif isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name):
            name = s.targets[0].id
            if name in declared:
                out.append(f"{pad}{name} = {_expr(s.value)};")
            elif depth > 1 and not declared.get("__function__"):
                raise Unsupported(f"the variable {name} is first set inside a block; set it before the block")
            else:
                declared[name] = True
                out.append(f"{pad}auto {name} = {_expr(s.value)};")
        elif isinstance(s, ast.AugAssign) and isinstance(s.target, ast.Name) and type(s.op) in _OPS:
            out.append(f"{pad}{s.target.id} {_OPS[type(s.op)]}= {_expr(s.value)};")
        elif isinstance(s, ast.If):
            out += [f"{pad}if ({_expr(s.test)}) {{", *_body(s.body, declared, depth + 1)]
            if s.orelse:
                out += [f"{pad}}} else {{", *_body(s.orelse, declared, depth + 1)]
            out.append(pad + "}")
        elif isinstance(s, ast.While) and not s.orelse:
            out += [f"{pad}while ({_expr(s.test)}) {{", *_body(s.body, declared, depth + 1), pad + "}"]
        elif isinstance(s, ast.For) and not s.orelse and isinstance(s.target, ast.Name) and isinstance(s.iter, ast.Call) \
                and getattr(s.iter.func, "id", "") == "range" and 1 <= len(s.iter.args) <= 2:
            args = [_expr(a) for a in s.iter.args]
            start, stop = (["0"] + args)[-2:]
            v = s.target.id
            out += [f"{pad}for (long long {v} = {start}; {v} < {stop}; ++{v}) {{", *_body(s.body, declared, depth + 1), pad + "}"]
        elif isinstance(s, ast.Return) and declared.get("__function__"):
            out.append(f"{pad}return {_expr(s.value) if s.value else ''};")
        else:
            raise Unsupported("the statement: " + ast.unparse(s).split("\n")[0])
    return out


def python_to_cpp(source):
    try:
        tree = ast.parse(source)
        functions, rest = [], []
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                a = node.args
                if a.defaults or a.vararg or a.kwarg or a.kwonlyargs or node.decorator_list:
                    raise Unsupported("default or keyword arguments")
                params = ", ".join(f"auto {p.arg}" for p in a.args)
                declared = {p.arg: True for p in a.args}
                declared["__function__"] = True
                functions += [f"auto {node.name}({params}) {{", *_body(node.body, declared, 1), "}", ""]
            else:
                rest.append(node)
        main = _body(rest, {}, 1)
    except SyntaxError as e:
        raise Unsupported(f"the Python code has a syntax error on line {e.lineno}")
    except RecursionError:
        raise Unsupported("code nested this deeply")
    return "\n".join(["#include <iostream>", "#include <string>", "", *functions, "int main() {", *main, "}", ""])
