from __future__ import annotations

from pathlib import Path

from paved.catalog.registry import CatalogRegistry
from paved.contracts.app_environment import (
    AppEnvironmentSpec,
    AppEnvironmentStatus,
    AppSpec,
    AppStatus,
    DatabaseSpec,
    DatabaseStatus,
    EnvironmentSpec,
    EnvironmentStatus,
    IngressSpec,
    IngressStatus,
    ObservabilitySpec,
    ObservabilityStatus,
    default_observability,
)
from paved.contracts.registry import ContractRegistry, ResourceDefinition
from paved.hub.api import Hub
from paved.store.file_store import FileStore
from paved.store.resource import Resource


def build_registry() -> ContractRegistry:
    registry = ContractRegistry()
    registry.register(
        ResourceDefinition(
            group="platform",
            version="v1",
            kind="AppEnvironment",
            spec_model=AppEnvironmentSpec,
            status_model=AppEnvironmentStatus,
            description="Self-service application environment (namespace, app, URL, database, cache, observability).",
            mutators=[default_observability],
        )
    )
    registry.register(
        ResourceDefinition(
            group="platform",
            version="v1",
            kind="Database",
            spec_model=DatabaseSpec,
            status_model=DatabaseStatus,
            description="Managed database instance (nested capability).",
        )
    )
    registry.register(
        ResourceDefinition(
            group="platform",
            version="v1",
            kind="Environment",
            spec_model=EnvironmentSpec,
            status_model=EnvironmentStatus,
            description="Isolated namespace with quota.",
        )
    )
    registry.register(
        ResourceDefinition(
            group="platform",
            version="v1",
            kind="App",
            spec_model=AppSpec,
            status_model=AppStatus,
            description="Running application workload.",
        )
    )
    registry.register(
        ResourceDefinition(
            group="platform",
            version="v1",
            kind="Ingress",
            spec_model=IngressSpec,
            status_model=IngressStatus,
            description="Public URL with TLS.",
        )
    )
    registry.register(
        ResourceDefinition(
            group="platform",
            version="v1",
            kind="Observability",
            spec_model=ObservabilitySpec,
            status_model=ObservabilityStatus,
            description="Dashboards and alert rules.",
        )
    )
    return registry


class Platform:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.resources_dir = data_dir / "resources"
        self.environments_dir = data_dir / "environments"
        self.resources_dir.mkdir(parents=True, exist_ok=True)
        self.environments_dir.mkdir(parents=True, exist_ok=True)

        self.registry = build_registry()
        self.store = FileStore(self.resources_dir)
        from paved.admission.pipeline import AdmissionPipeline

        self.admission = AdmissionPipeline(self.registry)
        self.hub = Hub(self.store, self.registry, self.admission)
        self.catalog = CatalogRegistry(data_dir / "catalog.json")

        from paved.controllers.app_environment import AppEnvironmentController
        from paved.controllers.database import DatabaseController
        from paved.controllers.runtime import ControllerRuntime

        self.runtime = ControllerRuntime(self.store)
        self.runtime.register(AppEnvironmentController(self.hub, self.environments_dir, self.catalog))
        self.runtime.register(DatabaseController(self.hub, self.environments_dir))

    def reconcile_all(self) -> None:
        self.runtime.reconcile_all()

    def apply(self, resource_dict: dict) -> Resource:
        resource = self.hub.apply(resource_dict)
        self.reconcile_all()
        refreshed = self.hub.get(
            resource.kind, resource.metadata.name, resource.metadata.namespace
        )
        return refreshed or resource

    def get(self, kind: str, name: str, namespace: str = "default") -> Resource | None:
        return self.hub.get(kind, name, namespace)

    def list(self, kind: str | None = None) -> list[Resource]:
        return self.hub.list(kind)

    def delete(self, kind: str, name: str, namespace: str = "default") -> Resource | None:
        resource = self.hub.delete(kind, name, namespace)
        self.reconcile_all()
        return resource
