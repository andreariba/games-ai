"""Decorators to compile functions with Numba, without losing their type hints."""

from collections.abc import Callable
from typing import Any, cast

from numba import njit


def compiled[F: Callable[..., Any]](function: F) -> F:
    return cast(F, njit(function))


def compiled_in_parallel[F: Callable[..., Any]](function: F) -> F:
    """The loops over `prange` are split between the cores of the processor."""
    return cast(F, njit(parallel=True)(function))
