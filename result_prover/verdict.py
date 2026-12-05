"""The verdict object every adapter returns."""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any


class Status(str, Enum):
    OK = "ok"
    EMPTY = "empty"
    ERROR = "error"
    SUSPICIOUS = "suspicious"


@dataclass
class Verdict:
    """A tool result plus enough evidence to judge it later.

    `evidence` is deliberately small and boring: status code, byte and row
    counts, resolvers, timings. It is what an agent needs to quote in one line
    instead of asserting "it works".
    """

    family: str
    call: str
    status: Status
    message: str
    count: int | None = None
    evidence: dict[str, Any] = field(default_factory=dict)
    value: Any = None

    @property
    def usable(self) -> bool:
        """True only when the result can be acted on as data."""
        return self.status is Status.OK and (self.count is None or self.count > 0)

    def line(self) -> str:
        """One line an agent can put in its own reasoning or a report."""
        bits = [f"{self.family}:{self.status.value.upper()}", self.call, self.message]
        if self.count is not None:
            bits.append(f"count={self.count}")
        for k in ("http_status", "bytes", "resolvers_agree", "duration_ms"):
            if k in self.evidence:
                bits.append(f"{k}={self.evidence[k]}")
        return " | ".join(str(b) for b in bits)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["status"] = self.status.value
        return d

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, default=str)


def render_many(verdicts: list[Verdict], limit: int = 20) -> str:
    """The block an agent gets instead of raw tool output."""
    if not verdicts:
        return "no results"
    lines = [v.line() for v in verdicts[:limit]]
    if len(verdicts) > limit:
        lines.append(f"... {len(verdicts) - limit} more")
    return "\n".join(lines)
