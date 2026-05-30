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

    def evaluate_at(time):
        def ch(name):
            channel = channels.get(name)
            if channel is None:
                raise FormulaError(f"Channel not found: {name}")
            return channel.get_value_at_time(time)

        result = eval(
            code,
            {"__builtins__": {}},
            {"ch": ch, **SAFE_FUNCTIONS, **SAFE_CONSTANTS},
        )
        result = float(result)
        return result if math.isfinite(result) else np.nan

    values = np.empty(len(time_array), dtype=float)
    for index, time in enumerate(time_array):
        try:
            values[index] = evaluate_at(float(time))
        except Exception:
            values[index] = np.nan

    return values, base_channel.frequency, references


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
