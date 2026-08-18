from __future__ import annotations

import pytest

from paved.bootstrap import Platform


@pytest.fixture
def platform(tmp_path):
    return Platform(tmp_path)


def test_apply_to_ready(platform):
    manifest = {
        "apiVersion": "platform/v1",
        "kind": "AppEnvironment",
        "metadata": {"name": "checkout", "namespace": "default"},
        "spec": {
            "team": "payments",
            "tier": "production",
            "image": "checkout:1.4.2",
            "domain": "checkout.acme.io",
            "components": {"database": "postgres", "cache": True},
            "observability": True,
        },
    }
    resource = platform.apply(manifest)

    assert resource.status["phase"] == "Ready"
    assert resource.status["url"] == "https://checkout.acme.io"
    assert resource.status["db_secret_ref"] == "environments/checkout/database/credentials"
    assert resource.status["dashboard_path"] is not None

    instances = platform.catalog.list_instances()
    assert any(i.name == "checkout" for i in instances)

    search = platform.catalog.search("app environment")
    assert len(search) >= 1
