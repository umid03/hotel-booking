from __future__ import annotations

from enum import Enum


class Comparison(Enum):
    LESS = "less"
    EQUAL = "equal"
    GREATER = "greater"
    CONCURRENT = "concurrent"


def compare(left: dict, right: dict) -> Comparison:
    left_keys = set(left)
    right_keys = set(right)
    if left_keys == right_keys:
        if all(left[key] == right[key] for key in left_keys):
            return Comparison.EQUAL
        if all(left[key] <= right[key] for key in left_keys):
            return Comparison.LESS
        if all(left[key] >= right[key] for key in left_keys):
            return Comparison.GREATER
    left_dominates = all(left.get(key, 0) >= value for key, value in right.items())
    right_dominates = all(right.get(key, 0) >= value for key, value in left.items())
    if left_dominates and left != right:
        return Comparison.GREATER
    if right_dominates and left != right:
        return Comparison.LESS
    if left == right:
        return Comparison.EQUAL
    return Comparison.CONCURRENT


MACHINE = "A"


def advance(version: dict) -> dict:
    return {**version, MACHINE: version.get(MACHINE, 0) + 1}
