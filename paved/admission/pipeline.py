from __future__ import annotations

from typing import Any

from paved.admission.policies import AdmissionError
from paved.admission.policies.rules import (
    validate_domain_zone,
    validate_production_no_latest,
    validate_team,
)
from paved.contracts.registry import ContractRegistry

DEFAULT_POLICIES = [
    validate_team,
    validate_domain_zone,
    validate_production_no_latest,
]


class AdmissionPipeline:
    """Layer E: validate → mutate → policy → persist."""

    def __init__(self, registry: ContractRegistry, policies: list | None = None) -> None:
        self.registry = registry
        self.policies = policies if policies is not None else DEFAULT_POLICIES

    def admit(self, resource: dict[str, Any]) -> dict[str, Any]:
        definition = self.registry.get_by_resource(resource)
        if definition is None:
            raise AdmissionError(
                f"unknown type {resource.get('kind')} ({resource.get('apiVersion')})"
            )

        spec = resource.get("spec", {})
        try:
            validated_spec = definition.validate_spec(spec)
        except Exception as exc:
            raise AdmissionError(f"schema validation failed: {exc}") from exc

        resource = {**resource, "spec": validated_spec}

        for policy in self.policies:
            policy(resource)

        return resource
