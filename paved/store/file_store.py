from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Callable

from paved.store.resource import Resource


class FileStore:
    """Layer 0: file-backed state store (etcd substitute)."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._watchers: list[Callable[[Resource, str], None]] = []

    def _path_for(self, resource: Resource) -> Path:
        group, _, kind = resource.gvk()
        group_dir = group.replace(".", "_") if group else "core"
        kind_dir = kind.lower()
        ns = resource.metadata.namespace
        name = resource.metadata.name
        return self.root / group_dir / kind_dir / ns / f"{name}.json"

    def _path_from_parts(self, group: str, kind: str, namespace: str, name: str) -> Path:
        group_dir = group.replace(".", "_") if group else "core"
        return self.root / group_dir / kind.lower() / namespace / f"{name}.json"

    def register_watcher(self, callback: Callable[[Resource, str], None]) -> None:
        self._watchers.append(callback)

    def _notify(self, resource: Resource, event: str) -> None:
        for watcher in self._watchers:
            watcher(resource, event)

    def write(self, resource: Resource) -> Resource:
        path = self._path_for(resource)
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            path.write_text(json.dumps(resource.to_dict(), indent=2) + "\n", encoding="utf-8")
            self._notify(resource, "write")
        return resource

    def get(self, group: str, kind: str, namespace: str, name: str) -> Resource | None:
        path = self._path_from_parts(group, kind, namespace, name)
        if not path.exists():
            return None
        with self._lock:
            data = json.loads(path.read_text(encoding="utf-8"))
        return Resource.from_dict(data)

    def delete(self, group: str, kind: str, namespace: str, name: str) -> bool:
        path = self._path_from_parts(group, kind, namespace, name)
        if not path.exists():
            return False
        with self._lock:
            data = json.loads(path.read_text(encoding="utf-8"))
            resource = Resource.from_dict(data)
            path.unlink()
            self._notify(resource, "delete")
        return True

    def list(self, group: str | None = None, kind: str | None = None) -> list[Resource]:
        results: list[Resource] = []
        if not self.root.exists():
            return results
        with self._lock:
            for path in self.root.rglob("*.json"):
                data = json.loads(path.read_text(encoding="utf-8"))
                resource = Resource.from_dict(data)
                g, _, k = resource.gvk()
                if group is not None and g != group:
                    continue
                if kind is not None and k.lower() != kind.lower():
                    continue
                results.append(resource)
        return results
