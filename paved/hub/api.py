from __future__ import annotations

from typing import Any

from paved.admission.pipeline import AdmissionPipeline
from paved.contracts.registry import ContractRegistry
from paved.store.file_store import FileStore
from paved.store.resource import Resource


class Hub:
    """Layer 0: single read/write boundary for all resources."""

    GROUP = "platform"

    def __init__(
        self,
        store: FileStore,
        registry: ContractRegistry,
        admission: AdmissionPipeline | None = None,
    ) -> None:
        self.store = store
        self.registry = registry
        self.admission = admission

    def apply(self, resource_dict: dict[str, Any], *, skip_admission: bool = False) -> Resource:
        if not skip_admission and self.admission is not None:
            resource_dict = self.admission.admit(resource_dict)

        resource = Resource.from_dict(resource_dict)
        existing = self.store.get(*self._gvk_parts(resource))
        if existing:
            resource.status = existing.status
            if existing.metadata.deletion_timestamp:
                resource.metadata.deletion_timestamp = existing.metadata.deletion_timestamp
                resource.metadata.finalizers = existing.metadata.finalizers
        return self.store.write(resource)

    def update_status(self, resource: Resource) -> Resource:
        """Controllers write status only through this path."""
        return self.store.write(resource)

    def get(self, kind: str, name: str, namespace: str = "default") -> Resource | None:
        return self.store.get(self.GROUP, kind, namespace, name)

    def list(self, kind: str | None = None) -> list[Resource]:
        return self.store.list(group=self.GROUP, kind=kind)

    def delete(self, kind: str, name: str, namespace: str = "default") -> Resource | None:
        resource = self.get(kind, name, namespace)
        if resource is None:
            return None
        if resource.metadata.finalizers:
            from paved.store.resource import utcnow_iso

            resource.metadata.deletion_timestamp = utcnow_iso()
            return self.store.write(resource)
        self.store.delete(self.GROUP, kind, namespace, name)
        return resource

    def remove_finalizer(self, resource: Resource, finalizer: str) -> Resource | None:
        if finalizer in resource.metadata.finalizers:
            resource.metadata.finalizers.remove(finalizer)
        if resource.metadata.deletion_timestamp and not resource.metadata.finalizers:
            self.store.delete(*self._gvk_parts(resource))
            return None
        return self.store.write(resource)

    @staticmethod
    def _gvk_parts(resource: Resource) -> tuple[str, str, str, str]:
        group, _, kind = resource.gvk()
        return group, kind, resource.metadata.namespace, resource.metadata.name
