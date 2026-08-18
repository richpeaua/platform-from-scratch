from __future__ import annotations

from typing import Protocol

from paved.store.file_store import FileStore
from paved.store.resource import Resource


class Controller(Protocol):
    kind: str

    def reconcile(self, resource: Resource) -> None:
        ...


class ControllerRuntime:
    """Layer V: level-triggered reconciliation loop."""

    def __init__(self, store: FileStore) -> None:
        self.store = store
        self._controllers: dict[str, Controller] = {}

    def register(self, controller: Controller) -> None:
        self._controllers[controller.kind.lower()] = controller

    def reconcile_all(self) -> None:
        # Two passes: child resources (Database) must reconcile before parent status is final.
        for _ in range(2):
            for kind, controller in self._controllers.items():
                for resource in self.store.list(kind=kind):
                    controller.reconcile(resource)
