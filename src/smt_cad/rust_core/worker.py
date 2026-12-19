"""Subprocess JSON-over-stdio worker client for smt-cad Pure Safe Rust core."""

from __future__ import annotations

from .bridge import find_worker_binary

__all__ = ['find_worker_binary']
