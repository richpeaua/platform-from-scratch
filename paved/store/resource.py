from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Condition(BaseModel):
    type: str
    status: str  # True | False | Unknown
    reason: str = ""
    message: str = ""
    last_transition_time: str = Field(default_factory=utcnow_iso)


class Metadata(BaseModel):
    name: str
    namespace: str = "default"
    labels: dict[str, str] = Field(default_factory=dict)
    owner_references: list[dict[str, str]] = Field(default_factory=list)
    finalizers: list[str] = Field(default_factory=list)
    deletion_timestamp: str | None = None


class Resource(BaseModel):
    apiVersion: str
    kind: str
    metadata: Metadata
    spec: dict[str, Any] = Field(default_factory=dict)
    status: dict[str, Any] = Field(default_factory=dict)

    def gvk(self) -> tuple[str, str, str]:
        group, version = self.apiVersion.split("/", 1) if "/" in self.apiVersion else ("", self.apiVersion)
        return group, version, self.kind

    def ref(self) -> str:
        return f"{self.metadata.namespace}/{self.metadata.name}"

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Resource:
        return cls.model_validate(data)
