from __future__ import annotations

from typing import Any

from paved.admission.policies import AdmissionError


ALLOWED_TEAMS = {"payments", "platform", "checkout", "identity"}


def validate_team(resource: dict[str, Any]) -> None:
    if resource.get("kind") != "AppEnvironment":
        return
    team = resource.get("spec", {}).get("team")
    if team not in ALLOWED_TEAMS:
        raise AdmissionError(
            f"team '{team}' is not in allowlist: {', '.join(sorted(ALLOWED_TEAMS))}"
        )


def validate_domain_zone(resource: dict[str, Any]) -> None:
    if resource.get("kind") != "AppEnvironment":
        return
    domain = resource.get("spec", {}).get("domain")
    if domain is None:
        return
    if not domain.endswith(".acme.io"):
        raise AdmissionError(f"domain '{domain}' must be under *.acme.io")


def validate_production_no_latest(resource: dict[str, Any]) -> None:
    if resource.get("kind") != "AppEnvironment":
        return
    spec = resource.get("spec", {})
    if spec.get("tier") == "production":
        image = spec.get("image", "")
        if image.endswith(":latest") or ":" not in image:
            raise AdmissionError(
                "production tier requires a pinned image tag (':latest' is forbidden)"
            )
