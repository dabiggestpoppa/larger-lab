"""SENSOR-B6-I15 — versioned policy bundle loading and cache invalidation.

``bloc_06/04`` §17 and F22/G12 freeze the version law this module implements: a
quality decision is reproducible only from

* the policy version,
* the dependency-graph version,
* the comparability-registry version,
* the T1 generation,
* the applicable scope,

and a cached decision is reusable only while ALL of those still match.  The
five carriers travel together (:class:`DecisionVersions`), so a change in one
cannot be forgotten beside an unchanged other.

Loading is offline and strict: every file must be present, declare a version and
declare itself synthetic.  A config that does not say it is synthetic is refused,
because the fabric has no authorization to treat fixture policy as real-provider
policy.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import Field, model_validator

from ..probes.enums import Granularity
from .enums import (
    DecisionReason,
    HistoricalLive,
    UniverseTier,
    UseCase,
)
from .models import (
    DecisionVersions,
    FailoverRoute,
    FrozenQualityModel,
    QuorumPolicy,
    RouteTable,
)
from .recovery import RecoveryPolicy
from .scoring import QualityScoringPolicy

__all__ = [
    "CONFIG_FILENAMES",
    "PolicyConfigError",
    "QualityPolicyBundle",
    "cache_is_valid",
    "invalidated_carriers",
    "load_policy_bundle",
]

#: The seven frozen quality config files (``bloc_06/06`` §2).  All are required:
#: a partial policy set would silently default a decision dimension.
CONFIG_FILENAMES: tuple[str, ...] = (
    "quality_policy.yaml",
    "redundancy_policy.yaml",
    "source_dependencies.yaml",
    "comparability_policy.yaml",
    "quorum_policy.yaml",
    "failover_routes.yaml",
    "recovery_policy.yaml",
)

#: The five version carriers of F22, in reporting order.
CARRIERS: tuple[str, ...] = (
    "quality_policy_version",
    "dependency_graph_version",
    "comparability_registry_version",
    "t1_generation",
    "quorum_policy_id",
)


class PolicyConfigError(ValueError):
    """A config file is missing, malformed, versionless or not synthetic."""


class QualityPolicyBundle(FrozenQualityModel):
    """The loaded, validated quality policy set."""

    quality: QualityScoringPolicy
    recovery: RecoveryPolicy
    quorum: tuple[QuorumPolicy, ...] = Field(min_length=1)
    routes: RouteTable
    redundancy: dict[str, Any]
    comparability: dict[str, Any]
    dependency_graph_version: str = Field(min_length=1)
    comparability_registry_version: str = Field(min_length=1)
    synthetic: bool

    @model_validator(mode="after")
    def _law(self) -> QualityPolicyBundle:
        if not self.synthetic:
            raise ValueError(
                "the shipped policy bundle must declare itself synthetic: the "
                "fabric is offline and holds no real-provider authorization"
            )
        if not self.routes.synthetic:
            raise ValueError("a route table in this bundle must be synthetic")
        ids = [policy.policy_id for policy in self.quorum]
        if len(set(ids)) != len(ids):
            raise ValueError(f"duplicate quorum policy ids: {sorted(ids)}")
        return self

    def quorum_policy(self, policy_id: str) -> QuorumPolicy:
        for policy in self.quorum:
            if policy.policy_id == policy_id:
                return policy
        raise KeyError(f"no quorum policy {policy_id!r} in this bundle")

    def versions(
        self,
        *,
        t1_generation: str,
        quorum_policy_id: str,
        reconciliation_version: str | None = None,
    ) -> DecisionVersions:
        """The five carriers for a decision, with the selected quorum policy named."""
        self.quorum_policy(quorum_policy_id)
        return DecisionVersions(
            quality_policy_version=self.quality.policy_version,
            dependency_graph_version=self.dependency_graph_version,
            comparability_registry_version=self.comparability_registry_version,
            t1_generation=t1_generation,
            quorum_policy_id=quorum_policy_id,
            reconciliation_version=reconciliation_version,
        )


def _read(config_dir: Path, name: str) -> dict[str, Any]:
    path = config_dir / name
    if not path.is_file():
        raise PolicyConfigError(f"missing policy file {name!r} in {config_dir}")
    try:
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:  # pragma: no cover - malformed fixture
        raise PolicyConfigError(f"{name}: invalid YAML: {error}") from error
    if not isinstance(loaded, dict):
        raise PolicyConfigError(f"{name}: expected a mapping document")
    if not loaded.get("version"):
        raise PolicyConfigError(f"{name}: missing a version")
    if loaded.get("synthetic") is not True:
        raise PolicyConfigError(
            f"{name}: must declare 'synthetic: true'; the fabric has no real-data "
            "authorization"
        )
    return loaded


def load_policy_bundle(config_dir: str | Path) -> QualityPolicyBundle:
    """Load and validate the seven quality config files from one directory."""
    directory = Path(config_dir)
    documents = {
        name: _read(directory, name) for name in CONFIG_FILENAMES
    }

    quality_doc = documents["quality_policy.yaml"]
    thresholds = quality_doc.get("status_thresholds") or {}
    quality = QualityScoringPolicy(
        policy_version=str(quality_doc["version"]),
        high_threshold=float(thresholds.get("high", 0.90)),
        good_threshold=float(thresholds.get("good", 0.75)),
        fair_threshold=float(thresholds.get("fair", 0.50)),
    )

    recovery_doc = documents["recovery_policy.yaml"]
    recovery = RecoveryPolicy(
        policy_version=str(recovery_doc["version"]),
        required_consecutive_successes=int(
            recovery_doc.get("required_consecutive_successes", 3)
        ),
        required_good_seconds=int(recovery_doc.get("required_good_seconds", 1800)),
        failure_threshold=int(recovery_doc.get("failure_threshold", 2)),
    )

    redundancy_doc = documents["redundancy_policy.yaml"]
    comparability_doc = documents["comparability_policy.yaml"]
    dependencies_doc = documents["source_dependencies.yaml"]

    quorum_doc = documents["quorum_policy.yaml"]
    policies = tuple(
        QuorumPolicy(
            **{
                **row,
                "sensor_family": row["sensor_family"],
                "universe_tier": UniverseTier(row["universe_tier"]),
                "use_case": UseCase(row["use_case"]),
                "historical_or_live": HistoricalLive(row["historical_or_live"]),
                "granularity": Granularity(row["granularity"]),
            }
        )
        for row in quorum_doc.get("policies", [])
    )

    routes_doc = documents["failover_routes.yaml"]

    def _routes(rows: list[dict[str, Any]]) -> tuple[FailoverRoute, ...]:
        return tuple(
            FailoverRoute(
                **{
                    **row,
                    "universe_tier": UniverseTier(row["universe_tier"]),
                    "historical_or_live": HistoricalLive(row["historical_or_live"]),
                    "granularity": Granularity(row["granularity"]),
                }
            )
            for row in rows
        )

    routes = RouteTable(
        version=str(routes_doc["version"]),
        historical=_routes(routes_doc.get("historical", [])),
        live=_routes(routes_doc.get("live", [])),
        synthetic=True,
    )

    return QualityPolicyBundle(
        quality=quality,
        recovery=recovery,
        quorum=policies,
        routes=routes,
        redundancy=redundancy_doc,
        comparability=comparability_doc,
        dependency_graph_version=str(dependencies_doc["version"]),
        comparability_registry_version=str(comparability_doc["version"]),
        synthetic=True,
    )


def invalidated_carriers(
    cached: DecisionVersions, current: DecisionVersions
) -> tuple[str, ...]:
    """Which version carriers changed.  Empty means the decision may be reused."""
    return tuple(
        carrier
        for carrier in CARRIERS
        if getattr(cached, carrier) != getattr(current, carrier)
    )


def cache_is_valid(cached: DecisionVersions, current: DecisionVersions) -> bool:
    """A cached decision is valid only when EVERY carrier still matches (F22)."""
    return not invalidated_carriers(cached, current)


def version_change_reason(
    cached: DecisionVersions, current: DecisionVersions
) -> DecisionReason | None:
    """The frozen reason for a cache miss, or ``None`` when nothing changed."""
    return (
        DecisionReason.POLICY_VERSION_CHANGED
        if not cache_is_valid(cached, current)
        else None
    )
