from __future__ import annotations

import pytest

from paved.bootstrap import Platform


@pytest.fixture
def platform(tmp_path):
    return Platform(tmp_path)


def test_reconcile_idempotent(platform):
    manifest = {
        "apiVersion": "platform/v1",
        "kind": "AppEnvironment",
        "metadata": {"name": "demo", "namespace": "default"},
        "spec": {
            "team": "platform",
            "tier": "dev",
            "image": "demo:1.0.0",
            "domain": "demo.acme.io",
            "components": {"database": "postgres", "cache": False},
        },
    }
    first = platform.apply(manifest)
    second = platform.apply(manifest)

    assert first.status["phase"] == "Ready"
    assert second.status["phase"] == "Ready"
    assert first.status["url"] == second.status["url"]

    children = platform.list("Database")
    assert len(children) == 1
    assert children[0].status["phase"] == "Ready"


def test_production_forces_ha_database(platform):
    manifest = {
        "apiVersion": "platform/v1",
        "kind": "AppEnvironment",
        "metadata": {"name": "prod", "namespace": "default"},
        "spec": {
            "team": "payments",
            "tier": "production",
            "image": "checkout:2.0.0",
            "domain": "checkout.acme.io",
            "components": {"database": "postgres", "cache": True},
        },
    }
    platform.apply(manifest)
    db = platform.get("Database", "prod")
    assert db is not None
    assert db.spec["ha"] is True
    assert db.spec["backups"] is True
