from __future__ import annotations

import hashlib

from paved.store.resource import Condition, Resource


def port_for(name: str) -> int:
    digest = hashlib.sha256(name.encode()).hexdigest()
    return 30000 + (int(digest[:4], 16) % 10000)


def set_condition(
    conditions: list[Condition], ctype: str, status: str, reason: str, message: str
) -> list[Condition]:
    updated = [c for c in conditions if c.type != ctype]
    updated.append(Condition(type=ctype, status=status, reason=reason, message=message))
    return updated


def owner_ref(owner: Resource) -> dict[str, str]:
    group, version, _ = owner.gvk()
    return {
        "apiVersion": f"{group}/{version}" if group else version,
        "kind": owner.kind,
        "name": owner.metadata.name,
        "namespace": owner.metadata.namespace,
    }
