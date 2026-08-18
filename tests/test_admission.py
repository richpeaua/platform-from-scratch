from __future__ import annotations

import pytest

from paved.admission.pipeline import AdmissionPipeline
from paved.admission.policies import AdmissionError
from paved.bootstrap import Platform, build_registry


@pytest.fixture
def registry():
    return build_registry()


@pytest.fixture
def admission(registry):
    return AdmissionPipeline(registry)


def test_rejects_unknown_team(admission):
    resource = {
        "apiVersion": "platform/v1",
        "kind": "AppEnvironment",
        "metadata": {"name": "bad"},
        "spec": {
            "team": "unknown-team",
            "tier": "dev",
            "image": "app:1.0.0",
        },
    }
    with pytest.raises(AdmissionError, match="allowlist"):
        admission.admit(resource)


def test_rejects_bad_domain(admission):
    resource = {
        "apiVersion": "platform/v1",
        "kind": "AppEnvironment",
        "metadata": {"name": "bad"},
        "spec": {
            "team": "payments",
            "tier": "dev",
            "image": "app:1.0.0",
            "domain": "checkout.example.com",
        },
    }
    with pytest.raises(AdmissionError, match="acme.io"):
        admission.admit(resource)


def test_rejects_production_latest(admission):
    resource = {
        "apiVersion": "platform/v1",
        "kind": "AppEnvironment",
        "metadata": {"name": "bad"},
        "spec": {
            "team": "payments",
            "tier": "production",
            "image": "checkout:latest",
            "domain": "checkout.acme.io",
        },
    }
    with pytest.raises(AdmissionError, match="latest"):
        admission.admit(resource)


def test_rejects_invalid_tier(admission):
    resource = {
        "apiVersion": "platform/v1",
        "kind": "AppEnvironment",
        "metadata": {"name": "bad"},
        "spec": {
            "team": "payments",
            "tier": "prod",
            "image": "checkout:1.0.0",
        },
    }
    with pytest.raises(AdmissionError, match="schema validation failed"):
        admission.admit(resource)


def test_applies_defaults(admission):
    resource = {
        "apiVersion": "platform/v1",
        "kind": "AppEnvironment",
        "metadata": {"name": "ok"},
        "spec": {
            "team": "payments",
            "tier": "dev",
            "image": "checkout:1.0.0",
        },
    }
    admitted = admission.admit(resource)
    assert admitted["spec"]["observability"] is True
