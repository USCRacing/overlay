import ast
import math
import string


class OverlayValidationError(ValueError):
    pass


_SAFE_GG_FUNCTIONS = {
    "abs": abs,
    "min": min,
    "max": max,
    "round": round,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "atan2": math.atan2,
    "sqrt": math.sqrt,
    "pow": pow,
    "log": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "floor": math.floor,
    "ceil": math.ceil,
    "radians": math.radians,
    "degrees": math.degrees,
}

_SAFE_GG_CONSTANTS = {
    "pi": math.pi,
    "e": math.e,
}

_SAFE_GG_AST_NODES = (
    ast.Expression,
    ast.BinOp,
    ast.UnaryOp,
    ast.Call,
    ast.Name,
    ast.Load,
    ast.Constant,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.FloorDiv,
    ast.Mod,
    ast.Pow,
    ast.USub,
    ast.UAdd,
)


def normalized_value_format(fmt):
    return fmt if fmt else "{value}"


def validate_value_format(fmt, sample_value=123.456):
    fmt = normalized_value_format(fmt)
    try:
        parsed_fields = string.Formatter().parse(fmt)
        fields = [
            field_name for _literal, field_name, _spec, _conversion in parsed_fields
        ]
    except ValueError as exc:
        raise OverlayValidationError(f"Format error: {exc}") from exc

    for field_name in fields:
        if field_name is None:
            continue
        if field_name != "value":
            raise OverlayValidationError("Use {value} as the only format field.")

    try:
        fmt.format(value=sample_value)
    except Exception as exc:
        raise OverlayValidationError(f"Format error: {exc}") from exc

    return fmt


def normalize_gg_transform(expression):
    return (expression or "x").strip() or "x"


def _parse_gg_transform(expression):
    expression = normalize_gg_transform(expression)
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise OverlayValidationError(f"Transform syntax error: {exc.msg}.") from exc

    allowed_names = {"x", *_SAFE_GG_FUNCTIONS, *_SAFE_GG_CONSTANTS}
    for node in ast.walk(tree):
        if not isinstance(node, _SAFE_GG_AST_NODES):
            raise OverlayValidationError("Transform uses unsupported syntax.")
        if isinstance(node, ast.Name) and node.id not in allowed_names:
            raise OverlayValidationError(f"Unknown name '{node.id}'. Use x for the sample value.")
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name):
                raise OverlayValidationError("Transform calls must use simple function names.")
            if node.func.id not in _SAFE_GG_FUNCTIONS:
                raise OverlayValidationError(f"Unsupported function: {node.func.id}")
            if node.keywords:
                raise OverlayValidationError("Keyword arguments are not supported.")

    return expression, compile(tree, "<gg-transform>", "eval")


def validate_gg_transform(expression, sample_value=1.234):
    expression, code = _parse_gg_transform(expression)
    try:
        result = eval(
            code,
            {"__builtins__": {}},
            {"x": float(sample_value), **_SAFE_GG_FUNCTIONS, **_SAFE_GG_CONSTANTS},
        )
        result = float(result)
    except Exception as exc:
        raise OverlayValidationError(f"Transform error: {exc}") from exc

    if not math.isfinite(result):
        raise OverlayValidationError("Transform must return a finite number.")
    return expression


def apply_gg_transform(value, expression):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(value):
        return 0.0

    try:
        _expression, code = _parse_gg_transform(expression)
        result = eval(
            code,
            {"__builtins__": {}},
            {"x": value, **_SAFE_GG_FUNCTIONS, **_SAFE_GG_CONSTANTS},
        )
        result = float(result)
    except Exception:
        return value

    return result if math.isfinite(result) else value
