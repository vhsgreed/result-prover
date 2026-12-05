"""Verdicts for tool results.

An agent cannot tell "the backend answered nothing" from "the backend is broken
and said nothing" when it only sees an empty list. This package turns a tool
result into a verdict with the evidence attached, so the difference is explicit.

Statuses:
  ok          the call did what it says, and returned something
  empty       the call succeeded and returned nothing (real "no results")
  error       the call failed, with a reason
  suspicious  succeeded, but the result contradicts what the call is for
"""
from .verdict import Verdict, Status, render_many
from . import adapters

__all__ = ["Verdict", "Status", "render_many", "adapters"]
__version__ = "0.1.0"
