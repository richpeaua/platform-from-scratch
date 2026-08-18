from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field

from paved.store.resource import Condition


class Tier(str, Enum):
    DEV = "dev"
    STAGING = "staging"
    PRODUCTION = "production"


class DatabaseKind(str, Enum):
    NONE = "none"
    POSTGRES = "postgres"
    MYSQL = "mysql"


class ComponentsSpec(BaseModel):
    database: DatabaseKind = DatabaseKind.NONE
    cache: bool = False


class AppEnvironmentSpec(BaseModel):
    team: str = Field(description="Owning team / cost center")
    tier: Tier = Field(description="Environment tier")
    image: str = Field(description="Container image reference")
    domain: str | None = Field(default=None, description="Public hostname (e.g. checkout.acme.io)")
    components: ComponentsSpec = Field(default_factory=ComponentsSpec)
    observability: bool = Field(default=True, description="Provision dashboards and alerts")


class AppEnvironmentStatus(BaseModel):
    phase: Literal["Pending", "Progressing", "Ready", "Failed", "Terminating"] = "Pending"
    url: str | None = None
    db_secret_ref: str | None = None
    dashboard_path: str | None = None
    conditions: list[Condition] = Field(default_factory=list)


class DatabaseSpec(BaseModel):
    engine: DatabaseKind
    ha: bool = False
    backups: bool = False
    storage_gb: int = 20


class DatabaseStatus(BaseModel):
    phase: Literal["Pending", "Progressing", "Ready", "Failed", "Terminating"] = "Pending"
    secret_ref: str | None = None
    endpoint: str | None = None
    conditions: list[Condition] = Field(default_factory=list)


class EnvironmentSpec(BaseModel):
    team: str
    tier: Tier


class EnvironmentStatus(BaseModel):
    phase: Literal["Pending", "Ready", "Terminating"] = "Pending"
    quota: dict[str, int] = Field(default_factory=dict)


class AppSpec(BaseModel):
    image: str
    port: int = 8080


class AppStatus(BaseModel):
    phase: Literal["Pending", "Ready", "Terminating"] = "Pending"
    port: int | None = None
    compose_path: str | None = None


class IngressSpec(BaseModel):
    domain: str


class IngressStatus(BaseModel):
    phase: Literal["Pending", "Ready", "Terminating"] = "Pending"
    url: str | None = None


class ObservabilitySpec(BaseModel):
    enabled: bool = True


class ObservabilityStatus(BaseModel):
    phase: Literal["Pending", "Ready", "Terminating"] = "Pending"
    dashboard_path: str | None = None


def default_observability(spec: dict) -> dict:
    if spec.get("observability") is None:
        spec["observability"] = True
    return spec
