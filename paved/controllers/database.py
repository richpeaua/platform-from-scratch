from __future__ import annotations

import json
from pathlib import Path

from paved.util import set_condition
from paved.contracts.app_environment import DatabaseSpec, DatabaseStatus
from paved.hub.api import Hub
from paved.store.resource import Resource


FINALIZER = "platform.io/database-cleanup"


class DatabaseController:
    """Nested capability: opaque fulfillment for database provisioning."""

    kind = "Database"

    def __init__(self, hub: Hub, environments_dir: Path) -> None:
        self.hub = hub
        self.environments_dir = environments_dir

    def reconcile(self, resource: Resource) -> None:
        spec = DatabaseSpec.model_validate(resource.spec)
        status = DatabaseStatus.model_validate(resource.status or {})

        if resource.metadata.deletion_timestamp:
            self._finalize_delete(resource)
            return

        if FINALIZER not in resource.metadata.finalizers:
            resource.metadata.finalizers.append(FINALIZER)
            self.hub.store.write(resource)

        status.phase = "Progressing"
        status.conditions = set_condition(
            status.conditions, "Progressing", "True", "Provisioning", "Creating database"
        )

        env_name = resource.metadata.name
        creds_dir = self.environments_dir / env_name / "database"
        creds_dir.mkdir(parents=True, exist_ok=True)

        endpoint = f"db-{env_name}.internal:5432" if spec.engine.value == "postgres" else f"db-{env_name}.internal:3306"
        secret_ref = f"environments/{env_name}/database/credentials"
        creds = {
            "engine": spec.engine.value,
            "endpoint": endpoint,
            "username": f"{env_name}_user",
            "password": f"generated-{env_name}",
            "ha": spec.ha,
            "backups": spec.backups,
            "storage_gb": spec.storage_gb,
        }
        (creds_dir / "credentials.json").write_text(json.dumps(creds, indent=2) + "\n", encoding="utf-8")

        status.phase = "Ready"
        status.endpoint = endpoint
        status.secret_ref = secret_ref
        status.conditions = set_condition(
            status.conditions, "Ready", "True", "Available", f"Database ready at {endpoint}"
        )
        status.conditions = set_condition(
            status.conditions, "Progressing", "False", "Complete", "Database provisioned"
        )

        resource.status = status.model_dump(mode="json")
        self.hub.update_status(resource)

    def _finalize_delete(self, resource: Resource) -> None:
        creds_dir = self.environments_dir / resource.metadata.name / "database"
        if creds_dir.exists():
            import shutil

            shutil.rmtree(creds_dir)
        self.hub.remove_finalizer(resource, FINALIZER)
