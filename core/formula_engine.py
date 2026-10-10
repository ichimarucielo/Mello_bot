"""Small, vectorized expression language. Never executes Python from contracts."""

import ast
import operator
from functools import reduce

import numpy as np
import pandas as pd


class FormulaEngine:
    BINARY = {
        ast.Add: operator.add, ast.Sub: operator.sub,
        ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.BitAnd: operator.and_, ast.BitOr: operator.or_,
    }
    COMPARE = {
        ast.Eq: operator.eq, ast.NotEq: operator.ne,
        ast.Lt: operator.lt, ast.LtE: operator.le,
        ast.Gt: operator.gt, ast.GtE: operator.ge,
    }
    FUNCTIONS = {
        "col": (1, 1), "abs": (1, 1), "round": (1, 2),
        "coalesce": (2, 2), "where": (3, 3),
        "safe_divide": (2, 2), "days_between": (2, 2),
        "is_null": (1, 1),
        "length": (1, 1), "contains": (2, 2),
    }

    @classmethod
    def parse(cls, expression: str) -> ast.Expression:
        if not isinstance(expression, str) or not expression.strip():
            raise ValueError("Fórmula deve ser uma expressão não vazia.")
        if len(expression) > 4096:
            raise ValueError("Fórmula excede 4096 caracteres.")
        try:
            tree = ast.parse(expression, mode="eval")
        except (SyntaxError, RecursionError) as error:
            raise ValueError("Sintaxe inválida na fórmula.") from error
        nodes = list(ast.walk(tree))
        if len(nodes) > 256:
            raise ValueError("Fórmula excede o limite de complexidade.")
        allowed = (
            ast.Expression, ast.Constant, ast.Name, ast.Load,
            ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare, ast.Call,
            ast.USub, ast.UAdd, ast.Not, ast.Invert, ast.And, ast.Or,
            *cls.BINARY, *cls.COMPARE,
        )
        for node in nodes:
            if not isinstance(node, allowed):
                raise ValueError(f"Elemento não permitido na fórmula: {type(node).__name__}")
            if isinstance(node, ast.Name) and node.id.startswith("__"):
                raise ValueError("Nome não permitido na fórmula.")
            if isinstance(node, ast.Call):
                if not isinstance(node.func, ast.Name) or node.func.id not in cls.FUNCTIONS:
                    raise ValueError("Função não permitida na fórmula.")
                low, high = cls.FUNCTIONS[node.func.id]
                if node.keywords or not low <= len(node.args) <= high:
                    raise ValueError(f"Argumentos inválidos para {node.func.id}.")
                if node.func.id == "col" and not (
                    isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)
                ):
                    raise ValueError('col requer um nome literal, por exemplo col("Valor Bruto").')
        return tree

    @staticmethod
    def _series(value, index):
        return value if isinstance(value, pd.Series) else pd.Series(value, index=index)

    @classmethod
    def evaluate(cls, expression: str, frame: pd.DataFrame):
        tree = cls.parse(expression)

        def divide(left, right):
            denominator = cls._series(right, frame.index)
            return left / denominator.mask(denominator.eq(0))

        def visit(node):
            if isinstance(node, ast.Constant):
                return node.value
            if isinstance(node, ast.Name):
                if node.id not in frame.columns:
                    raise ValueError(f"Coluna não encontrada na fórmula: {node.id}")
                return frame[node.id]
            if isinstance(node, ast.BinOp):
                left, right = visit(node.left), visit(node.right)
                if isinstance(node.op, ast.Div):
                    return divide(left, right)
                return cls.BINARY[type(node.op)](left, right)
            if isinstance(node, ast.UnaryOp):
                value = visit(node.operand)
                if isinstance(node.op, (ast.Not, ast.Invert)):
                    if not pd.api.types.is_bool_dtype(cls._series(value, frame.index).dtype):
                        raise ValueError("Negação requer uma expressão booleana.")
                    return ~value if isinstance(value, pd.Series) else not value
                return -value if isinstance(node.op, ast.USub) else +value
            if isinstance(node, ast.BoolOp):
                op = operator.and_ if isinstance(node.op, ast.And) else operator.or_
                values = [visit(value) for value in node.values]
                if any(not pd.api.types.is_bool_dtype(cls._series(value, frame.index).dtype) for value in values):
                    raise ValueError("and/or requerem expressões booleanas.")
                return reduce(op, values)
            if isinstance(node, ast.Compare):
                left = visit(node.left)
                results = []
                for op, right_node in zip(node.ops, node.comparators):
                    right = visit(right_node)
                    results.append(cls.COMPARE[type(op)](left, right))
                    left = right
                return reduce(operator.and_, results)
            if isinstance(node, ast.Call):
                name = node.func.id
                args = [visit(arg) for arg in node.args]
                if name == "col":
                    if args[0] not in frame.columns:
                        raise ValueError(f"Coluna não encontrada na fórmula: {args[0]}")
                    return frame[args[0]]
                if name == "abs":
                    return abs(args[0])
                if name == "round":
                    return round(args[0], args[1] if len(args) == 2 else 0)
                if name == "coalesce":
                    return cls._series(args[0], frame.index).fillna(args[1])
                if name == "is_null":
                    return pd.isna(args[0])
                if name == "length":
                    return cls._series(args[0], frame.index).astype("string").str.len()
                if name == "contains":
                    if not isinstance(args[1], str):
                        raise ValueError("contains requer um texto literal para buscar.")
                    return cls._series(args[0], frame.index).astype("string").str.contains(args[1], regex=False, na=False)
                if name == "safe_divide":
                    return divide(*args)
                if name == "days_between":
                    left, right = [pd.to_datetime(cls._series(arg, frame.index), errors="raise") for arg in args]
                    return (left - right).dt.total_seconds() / 86400
                if name == "where":
                    condition = cls._series(args[0], frame.index)
                    if not pd.api.types.is_bool_dtype(condition.dtype):
                        raise ValueError("where requer uma condição booleana.")
                    return cls._series(args[1], frame.index).where(condition.fillna(False), args[2])
            raise ValueError("Expressão não suportada.")

        result = visit(tree.body)
        if isinstance(result, pd.Series) and pd.api.types.is_numeric_dtype(result.dtype):
            result = result.replace([np.inf, -np.inf], np.nan)
        return result
