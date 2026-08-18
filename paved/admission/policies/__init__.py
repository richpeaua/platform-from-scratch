from __future__ import annotations

from typing import Any, Protocol


class Policy(Protocol):
    def validate(self, resource: dict[str, Any]) -> None:
        """Raise AdmissionError if policy violated."""


class AdmissionError(Exception):
    pass
