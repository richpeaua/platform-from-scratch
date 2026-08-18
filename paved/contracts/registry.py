from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Type

from pydantic import BaseModel


@dataclass
class ResourceDefinition:
    group: str
    version: str
    kind: str
    spec_model: Type[BaseModel]
    status_model: Type[BaseModel] | None = None
    description: str = ""
    mutators: list[Callable[[dict[str, Any]], dict[str, Any]]] = field(default_factory=list)

    @property
    def api_version(self) -> str:
        return f"{self.group}/{self.version}" if self.group else self.version

    def validate_spec(self, spec: dict[str, Any]) -> dict[str, Any]:
        validated = self.spec_model.model_validate(spec)
        result = validated.model_dump(mode="json")
        for mutator in self.mutators:
            result = mutator(result)
        return result

    def explain(self) -> str:
        schema = self.spec_model.model_json_schema()
        lines = [
            f"KIND:     {self.kind}",
            f"VERSION:  {self.api_version}",
            f"GROUP:    {self.group or 'core'}",
            "",
            self.description,
            "",
            "FIELDS:",
        ]
        props = schema.get("properties", {})
        for name, info in props.items():
            desc = info.get("description", "")
            enum = info.get("enum")
            default = info.get("default")
            detail = f"  {name}"
            if enum:
                detail += f" (enum: {', '.join(map(str, enum))})"
            if default is not None:
                detail += f" [default: {default}]"
            if desc:
                detail += f" — {desc}"
            lines.append(detail)
        return "\n".join(lines)


class ContractRegistry:
    """Layer P: type registry (CRD equivalent)."""

    def __init__(self) -> None:
        self._defs: dict[tuple[str, str], ResourceDefinition] = {}

    def register(self, definition: ResourceDefinition) -> None:
        key = (definition.kind.lower(), definition.api_version)
        self._defs[key] = definition

    def get(self, kind: str, api_version: str) -> ResourceDefinition | None:
        return self._defs.get((kind.lower(), api_version))

    def get_by_resource(self, resource: dict[str, Any]) -> ResourceDefinition | None:
        kind = resource.get("kind", "")
        api_version = resource.get("apiVersion", "")
        return self.get(kind, api_version)

    def list_definitions(self) -> list[ResourceDefinition]:
        return list(self._defs.values())
