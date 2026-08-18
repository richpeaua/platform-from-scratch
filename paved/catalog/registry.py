from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class CapabilityEntry:
    name: str
    title: str
    description: str
    owner: str
    lifecycle: str
    tags: list[str] = field(default_factory=list)
    docs: str = ""


@dataclass
class InstanceEntry:
    capability: str
    name: str
    url: str
    owner: str
    links: dict[str, str] = field(default_factory=dict)


class CatalogRegistry:
    """Layer D: discoverable catalog of capabilities and instances."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.capabilities = self._default_capabilities()
        self.instances: list[InstanceEntry] = []
        self._load()

    def _default_capabilities(self) -> list[CapabilityEntry]:
        return [
            CapabilityEntry(
                name="app-environment",
                title="Application Environment",
                description="Self-service production-ready environment: namespace, app, URL, database, cache, observability.",
                owner="team-platform",
                lifecycle="production",
                tags=["environment", "app", "self-service", "deployment"],
                docs="See examples/checkout-env.yaml",
            ),
        ]

    def _load(self) -> None:
        if not self.path.exists():
            return
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.instances = [InstanceEntry(**item) for item in data.get("instances", [])]

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "instances": [
                {
                    "capability": i.capability,
                    "name": i.name,
                    "url": i.url,
                    "owner": i.owner,
                    "links": i.links,
                }
                for i in self.instances
            ]
        }
        self.path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    def list_capabilities(self) -> list[CapabilityEntry]:
        return list(self.capabilities)

    def list_instances(self) -> list[InstanceEntry]:
        return list(self.instances)

    def register_instance(
        self,
        capability: str,
        name: str,
        url: str,
        owner: str,
        links: dict[str, str] | None = None,
    ) -> None:
        self.instances = [i for i in self.instances if not (i.capability == capability and i.name == name)]
        self.instances.append(
            InstanceEntry(
                capability=capability,
                name=name,
                url=url,
                owner=owner,
                links=links or {},
            )
        )
        self._save()

    def remove_instance(self, capability: str, name: str) -> None:
        self.instances = [i for i in self.instances if not (i.capability == capability and i.name == name)]
        self._save()

    def search(self, query: str) -> list[CapabilityEntry]:
        tokens = query.lower().split()
        results = []
        for cap in self.capabilities:
            haystack = " ".join([cap.title, cap.description, cap.name, " ".join(cap.tags)]).lower()
            if all(token in haystack for token in tokens):
                results.append(cap)
        return results
