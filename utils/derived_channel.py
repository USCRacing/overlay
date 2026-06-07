import ast
import math

import numpy as np


class FormulaError(ValueError):
    pass


SAFE_FUNCTIONS = {
    "abs": abs,
    "min": min,
    "max": max,
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "radians": math.radians,
    "degrees": math.degrees,
    "log": math.log,
    "exp": math.exp,
}

def _array_min(*values):
    if not values:
        raise ValueError("min() expects at least one argument.")
    result = values[0]
    for value in values[1:]:
        result = np.minimum(result, value)
    return result


def _array_max(*values):
    if not values:
        raise ValueError("max() expects at least one argument.")
    result = values[0]
    for value in values[1:]:
        result = np.maximum(result, value)
    return result


VECTOR_SAFE_FUNCTIONS = {
    "abs": np.abs,
    "min": _array_min,
    "max": _array_max,
    "sqrt": np.sqrt,
    "sin": np.sin,
    "cos": np.cos,
    "tan": np.tan,
    "radians": np.radians,
    "degrees": np.degrees,
    "log": np.log,
    "exp": np.exp,
}


SAFE_CONSTANTS = {
    "pi": math.pi,
    "e": math.e,
}

SAFE_AST_NODES = (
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
    ast.Pow,
    ast.USub,
    ast.UAdd,
)


def _parse_formula(formula):
    formula = (formula or "").strip()
    if not formula:
        raise FormulaError("Enter a formula.")
    try:
        return ast.parse(formula, mode="eval")
    except SyntaxError as exc:
        raise FormulaError(f"Formula syntax error: {exc.msg}.") from exc


def referenced_channels(formula, telemetry_data):
    tree = _parse_formula(formula)
    channel_names = set(telemetry_data.get_channel_names())
    references = set()

    for node in ast.walk(tree):
        if not isinstance(node, SAFE_AST_NODES):
            raise FormulaError("Formula uses unsupported syntax.")

        if isinstance(node, ast.Name):
            allowed_names = {*SAFE_FUNCTIONS, *SAFE_CONSTANTS, "ch"}
            if node.id not in allowed_names:
                raise FormulaError(f"Unknown name '{node.id}'. Use ch(\"Channel Name\").")

        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name):
                raise FormulaError("Formula calls must use simple function names.")
            if node.func.id == "ch":
                if len(node.args) != 1 or node.keywords:
                    raise FormulaError("ch() expects exactly one channel name.")
                arg = node.args[0]
                if not isinstance(arg, ast.Constant) or not isinstance(arg.value, str):
                    raise FormulaError("ch() channel names must be double-quoted text.")
                if arg.value not in channel_names:
                    raise FormulaError(f"Channel not found: {arg.value}")
                references.add(arg.value)
            elif node.func.id not in SAFE_FUNCTIONS:
                raise FormulaError(f"Unsupported function: {node.func.id}")
            elif node.keywords:
                raise FormulaError("Keyword arguments are not supported.")

    if not references:
        raise FormulaError("Formula must reference at least one channel with ch(\"Name\").")

    return sorted(references)


def evaluate_formula_samples(telemetry_data, formula, base_channel_name):
    base_channel = telemetry_data.get_channel(base_channel_name)
    if base_channel is None:
        raise FormulaError("Choose a valid base channel.")

    references = referenced_channels(formula, telemetry_data)
    channels = {name: telemetry_data.get_channel(name) for name in references}
    tree = _parse_formula(formula)
    code = compile(tree, "<derived-channel>", "eval")
    time_array = base_channel.get_time_array()

    interpolated_channels = {
        name: _interpolate_channel(channel, time_array) for name, channel in channels.items()
    }

    def ch(name):
        values = interpolated_channels.get(name)
        if values is None:
            raise FormulaError(f"Channel not found: {name}")
        return values

    try:
        with np.errstate(all="ignore"):
            result = eval(
                code,
                {"__builtins__": {}},
                {"ch": ch, **VECTOR_SAFE_FUNCTIONS, **SAFE_CONSTANTS},
            )
    except Exception:
        values = np.full(len(time_array), np.nan, dtype=float)
    else:
        values = _normalize_result(result, len(time_array))

    return values, base_channel.frequency, references


def _interpolate_channel(channel, time_array):
    if len(time_array) == 0:
        return np.array([], dtype=float)

    channel_time = channel.get_time_array()
    if len(channel_time) == 0 or len(channel.data) == 0:
        return np.full(len(time_array), np.nan, dtype=float)

    return np.interp(time_array, channel_time, channel.data)


def _normalize_result(result, sample_count):
    values = np.asarray(result, dtype=float)
    if values.shape == ():
        values = np.full(sample_count, float(values), dtype=float)
    else:
        try:
            values = np.broadcast_to(values, (sample_count,)).astype(float, copy=True)
        except ValueError:
            return np.full(sample_count, np.nan, dtype=float)
    values[~np.isfinite(values)] = np.nan
    return values


def summarize_values(values):
    finite = values[np.isfinite(values)]
    if len(finite) == 0:
        return {
            "sample_count": len(values),
            "valid_count": 0,
            "min": None,
            "max": None,
        }
    return {
        "sample_count": len(values),
        "valid_count": len(finite),
        "min": float(np.min(finite)),
        "max": float(np.max(finite)),
    }
