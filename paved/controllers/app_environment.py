from __future__ import annotations

import json
from pathlib import Path

from paved.util import owner_ref, port_for, set_condition
from paved.catalog.registry import CatalogRegistry
from paved.contracts.app_environment import (
    AppEnvironmentSpec,
    AppEnvironmentStatus,
    AppSpec,
    DatabaseKind,
    DatabaseSpec,
    EnvironmentSpec,
    IngressSpec,
    ObservabilitySpec,
    Tier,
)
from paved.hub.api import Hub
from paved.store.resource import Resource


FINALIZER = "platform.io/app-environment-cleanup"


class AppEnvironmentController:
    kind = "AppEnvironment"

    def __init__(self, hub: Hub, environments_dir: Path, catalog: CatalogRegistry) -> None:
        self.hub = hub
        self.environments_dir = environments_dir
        self.catalog = catalog

    def reconcile(self, resource: Resource) -> None:
        spec = AppEnvironmentSpec.model_validate(resource.spec)
        status = AppEnvironmentStatus.model_validate(resource.status or {})

        if resource.metadata.deletion_timestamp:
            self._finalize_delete(resource)
            return

        if FINALIZER not in resource.metadata.finalizers:
            resource.metadata.finalizers.append(FINALIZER)
            self.hub.store.write(resource)

        status.phase = "Progressing"
        status.conditions = set_condition(
            status.conditions, "Progressing", "True", "Reconciling", "Building environment"
        )

        env_name = resource.metadata.name
        env_dir = self.environments_dir / env_name
        env_dir.mkdir(parents=True, exist_ok=True)

        env_child = self._ensure_child(
            resource,
            "Environment",
            env_name,
            EnvironmentSpec(team=spec.team, tier=spec.tier).model_dump(mode="json"),
        )
        env_child.status = {
            "phase": "Ready",
            "quota": {"cpu": 4, "memory_gb": 8, "pods": 20},
        }
        self.hub.update_status(env_child)

        port = self._ensure_app(resource, spec, env_dir)
        url = self._ensure_ingress(resource, spec)
        db_secret = self._ensure_database(resource, spec)
        dashboard = self._ensure_observability(resource, spec, env_dir)

        status.url = url
        status.db_secret_ref = db_secret
        status.dashboard_path = dashboard
        status.phase = "Ready"
        status.conditions = set_condition(
            status.conditions, "Ready", "True", "Provisioned", f"Environment ready at {url}"
        )
        status.conditions = set_condition(
            status.conditions, "Progressing", "False", "Complete", "Reconciliation finished"
        )

        resource.status = status.model_dump(mode="json")
        self.hub.update_status(resource)

        self.catalog.register_instance(
            capability="app-environment",
            name=resource.metadata.name,
            url=url or "",
            owner=spec.team,
            links={
                "database": db_secret or "",
                "dashboard": dashboard or "",
                "port": str(port),
            },
        )

    def _ensure_child(
        self,
        owner: Resource,
        kind: str,
        name: str,
        spec: dict,
    ) -> Resource:
        existing = self.hub.get(kind, name, owner.metadata.namespace)
        child_dict = {
            "apiVersion": "platform/v1",
            "kind": kind,
            "metadata": {
                "name": name,
                "namespace": owner.metadata.namespace,
                "ownerReferences": [owner_ref(owner)],
            },
            "spec": spec,
        }
        if existing:
            child_dict["status"] = existing.status
        return self.hub.apply(child_dict, skip_admission=True)

    def _ensure_app(self, owner: Resource, spec: AppEnvironmentSpec, env_dir: Path) -> int:
        name = owner.metadata.name
        port = port_for(name)
        compose = {
            "services": {
                "app": {
                    "image": spec.image,
                    "ports": [f"{port}:8080"],
                }
            }
        }
        compose_path = env_dir / "docker-compose.yml"
        compose_path.write_text(json.dumps(compose, indent=2) + "\n", encoding="utf-8")

        child = self._ensure_child(
            owner,
            "App",
            name,
            AppSpec(image=spec.image, port=port).model_dump(mode="json"),
        )
        child.status = {
            "phase": "Ready",
            "port": port,
            "compose_path": str(compose_path),
        }
        self.hub.update_status(child)
        return port

    def _ensure_ingress(self, owner: Resource, spec: AppEnvironmentSpec) -> str | None:
        if not spec.domain:
            return None
        url = f"https://{spec.domain}"
        child = self._ensure_child(
            owner,
            "Ingress",
            owner.metadata.name,
            IngressSpec(domain=spec.domain).model_dump(mode="json"),
        )
        child.status = {"phase": "Ready", "url": url}
        self.hub.update_status(child)
        return url

    def _ensure_database(self, owner: Resource, spec: AppEnvironmentSpec) -> str | None:
        db_kind = spec.components.database
        if db_kind == DatabaseKind.NONE:
            return None

        ha = spec.tier == Tier.PRODUCTION
        backups = spec.tier == Tier.PRODUCTION
        child = self._ensure_child(
            owner,
            "Database",
            owner.metadata.name,
            DatabaseSpec(engine=db_kind, ha=ha, backups=backups).model_dump(mode="json"),
        )
        db = self.hub.get("Database", owner.metadata.name, owner.metadata.namespace)
        if db and db.status.get("secret_ref"):
            return db.status["secret_ref"]
        return None

    def _ensure_observability(
        self, owner: Resource, spec: AppEnvironmentSpec, env_dir: Path
    ) -> str | None:
        if not spec.observability:
            return None
        dashboard_path = env_dir / "dashboard.json"
        dashboard_path.write_text(
            json.dumps({"title": owner.metadata.name, "panels": []}, indent=2) + "\n",
            encoding="utf-8",
        )
        child = self._ensure_child(
            owner,
            "Observability",
            owner.metadata.name,
            ObservabilitySpec(enabled=True).model_dump(mode="json"),
        )
        child.status = {"phase": "Ready", "dashboard_path": str(dashboard_path)}
        self.hub.update_status(child)
        return str(dashboard_path)

    def _finalize_delete(self, resource: Resource) -> None:
        name = resource.metadata.name
        namespace = resource.metadata.namespace
        for kind in ["Observability", "Ingress", "App", "Database", "Environment"]:
            child = self.hub.get(kind, name, namespace)
            if child:
                self.hub.store.delete(Hub.GROUP, kind, namespace, name)

        env_dir = self.environments_dir / name
        if env_dir.exists():
            import shutil

            shutil.rmtree(env_dir)

        self.catalog.remove_instance("app-environment", name)
        self.hub.remove_finalizer(resource, FINALIZER)
