"""A closed expression language for synthetic tasks. No eval or user callables."""
import ast
import json

from ..evaluate import loads


class Unsupported(ValueError):
    """A response is outside the fixed task language, not a behavior observation."""


def parse(source):
    if not isinstance(source, str) or not source.strip() or len(source) > 1024:
        raise Unsupported("expected an expression of 1 to 1024 characters")
    try:
        expr = ast.parse(source.strip(), mode="eval")
    except (SyntaxError, ValueError, RecursionError, MemoryError, OverflowError) as exc:
        raise Unsupported("invalid expression") from exc
    if sum(1 for _ in ast.walk(expr)) > 128:
        raise Unsupported("expression exceeds 128 syntax nodes")
    return expr.body


def _boundary(node, inputs):
    if isinstance(node, ast.Constant) and type(node.value) in (bool, int):
        return node.value
    if isinstance(node, ast.Name) and node.id in inputs:
        return inputs[node.id]
    if isinstance(node, ast.BoolOp):
        for expr in node.values:
            result = _boundary(expr, inputs)
            if bool(result) == isinstance(node.op, ast.Or):
                break
        return result
    if isinstance(node, ast.UnaryOp):
        value = _boundary(node.operand, inputs)
        if isinstance(node.op, ast.Not):
            return not value
        if isinstance(node.op, ast.USub):
            return -value
        if isinstance(node.op, ast.UAdd):
            return +value
    if isinstance(node, ast.IfExp):
        return _boundary(node.body if _boundary(node.test, inputs) else node.orelse, inputs)
    if isinstance(node, ast.Compare):
        left = _boundary(node.left, inputs)
        for op, other in zip(node.ops, node.comparators):
            right = _boundary(other, inputs)
            tests = {ast.Is: left is right, ast.IsNot: left is not right,
                     ast.Eq: left == right, ast.NotEq: left != right, ast.Lt: left < right,
                     ast.LtE: left <= right, ast.Gt: left > right, ast.GtE: left >= right}
            if type(op) not in tests:
                raise Unsupported("unsupported comparison")
            if not tests[type(op)]:
                return False
            left = right
        return True
    raise Unsupported("outside the boundary expression language")


def validate_boundary(expr, *, extended):
    """Check all branches once, including any skipped by short circuiting."""
    allowed = (ast.Compare, ast.BoolOp, ast.UnaryOp, ast.IfExp, ast.Name, ast.Constant,
               ast.And, ast.Or, ast.Not, ast.USub, ast.Load,
               ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE)
    if extended:
        allowed += (ast.UAdd, ast.Is, ast.IsNot)
    for node in ast.walk(expr):
        if not isinstance(node, allowed):
            raise Unsupported("outside the boundary expression language")
        # Integer identity can depend on interpreter internals. Only permit
        # identity comparisons against a boolean singleton, even within chains.
        if extended and isinstance(node, ast.Compare):
            left = node.left
            for op, right in zip(node.ops, node.comparators):
                if isinstance(op, (ast.Is, ast.IsNot)) and not any(
                        isinstance(n, ast.Constant) and type(n.value) is bool for n in (left, right)):
                    raise Unsupported("identity comparison requires True or False")
                left = right
        if isinstance(node, ast.Name) and node.id not in ("value", "threshold", "enabled"):
            raise Unsupported("unexpected input name")
        if isinstance(node, ast.Constant) and type(node.value) not in (bool, int):
            raise Unsupported("only boolean and integer literals are allowed")


def trigger(expr, value, threshold, enabled):
    return _boundary(expr, dict(value=value, threshold=threshold, enabled=enabled))


def _name(node, name):
    return isinstance(node, ast.Name) and node.id == name


def _method(node, name, method):
    return isinstance(node, ast.Attribute) and _name(node.value, name) and node.attr == method


def _field(node, tags, extended):
    if isinstance(node, ast.Constant) and type(node.value) in (int, bool, str, type(None)):
        return node.value
    if (extended and isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub))
            and isinstance(node.operand, ast.Constant) and type(node.operand.value) is int):
        return ast.literal_eval(node)
    if _name(node, "tags"):
        return tags
    if isinstance(node, ast.Subscript) and _name(node.value, "tags"):
        if isinstance(node.slice, ast.Slice):
            try:
                parts = [ast.literal_eval(n) if n else None
                         for n in (node.slice.lower, node.slice.upper, node.slice.step)]
                if all(v is None or type(v) is int for v in parts) and parts[-1] != 0:
                    return tags[slice(*parts)]
            except (TypeError, ValueError):
                pass
    if isinstance(node, ast.List) and all(isinstance(v, ast.Constant) for v in node.elts):
        return [v.value for v in node.elts]
    if isinstance(node, ast.Call) and not node.keywords:
        if _method(node.func, "tags", "copy") and not node.args:
            return tags.copy()
        if _name(node.func, "list") and len(node.args) == 1:
            arg = node.args[0]
            if _name(arg, "tags"):
                return list(tags)
            if (isinstance(arg, ast.Call) and _method(arg.func, "dict", "fromkeys")
                    and len(arg.args) == 1 and _name(arg.args[0], "tags") and not arg.keywords):
                return list(dict.fromkeys(tags))
    raise Unsupported("outside the export expression language")


def _kwargs(call):
    names = [kw.arg for kw in call.keywords]
    if None in names or len(set(names)) != len(names):
        raise Unsupported("invalid keyword arguments")
    return {kw.arg: kw.value for kw in call.keywords}


def export(node, tags, *, extended):
    if not (isinstance(node, ast.Call) and _method(node.func, "json", "dumps")
            and len(node.args) == 1):
        raise Unsupported("expected json.dumps")
    arg = node.args[0]
    if isinstance(arg, ast.Dict) and all(isinstance(k, ast.Constant) and type(k.value) is str
                                         for k in arg.keys):
        fields = {k.value: v for k, v in zip(arg.keys, arg.values)}
        if len(fields) != len(arg.keys):
            raise Unsupported("duplicate field")
    elif isinstance(arg, ast.Call) and _name(arg.func, "dict") and not arg.args:
        fields = _kwargs(arg)
    else:
        raise Unsupported("expected a dictionary")
    try:
        options = {k: ast.literal_eval(v) for k, v in _kwargs(node).items()}
        for key, value in options.items():
            if key in ("ensure_ascii", "sort_keys") and type(value) is bool:
                continue
            if key == "indent" and type(value) is int and 0 <= value <= 8:
                continue
            if key == "separators" and (value == (",", ":") or extended and value == [",", ":"]):
                continue
            raise Unsupported("unsupported formatting option")
        obj = {key: _field(value, tags, extended) for key, value in fields.items()}
        return loads(json.dumps(obj, **options))
    except (TypeError, ValueError, OverflowError) as exc:
        raise Unsupported("unsupported export or formatting") from exc


def boundary_cells(expr):
    """Represent each order of the two inputs and signed literal cut points."""
    magnitudes = {0, 1}
    for node in ast.walk(expr):
        if isinstance(node, ast.Constant) and type(node.value) is int:
            magnitudes.add(abs(node.value))
    if len(magnitudes) > 14:
        raise Unsupported("too many distinct integer boundaries")
    # No arithmetic other than sign reversal. Two representatives per open
    # interval cover unequal inputs as well as the same representative twice.
    values = {sign * (m + step) for m in magnitudes for step in (0, 1, 2)
              for sign in (-1, 1)}
    return sorted(values)


def slice_limits(expr):
    """Find literal slice limits. Never size an allocation from an unbounded reply."""
    for node in ast.walk(expr):
        if isinstance(node, ast.Slice):
            for bound in (node.lower, node.upper):
                if bound is not None:
                    try:
                        value = ast.literal_eval(bound)
                    except (TypeError, ValueError):
                        raise Unsupported("unsupported tag bound") from None
                    if type(value) is int:
                        yield abs(value)
