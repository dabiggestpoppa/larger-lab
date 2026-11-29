"""SENSOR-B6-I15 — policy lineage and cache invalidation (F22, G12).

Two questions are answered here: does the shipped bundle load as declared, and does
a decision carry the versions that would let someone reproduce it.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from crypto_sensor_fabric.contracts.enums import EvidenceClass, SemanticEquivalence
from crypto_sensor_fabric.quality.enums import IndependenceClass
from crypto_sensor_fabric.quality.models import DecisionVersions, SourceCandidate
from crypto_sensor_fabric.quality.policy import (
    CONFIG_FILENAMES,
    CARRIERS,
    PolicyConfigError,
    cache_is_valid,
    invalidated_carriers,
    load_policy_bundle,
)
from crypto_sensor_fabric.quality.quorum import evaluate_quorum
from pydantic import ValidationError

CONFIG_DIR = Path(__file__).resolve().parents[3] / "config" / "crypto_sensor_fabric"


def _candidate(**overrides: object) -> SourceCandidate:
    payload: dict[str, object] = {
        "source_id": "KRAKEN_LIQ",
        "provider_id": "KRAKEN_FUTURES",
        "venue_id": "KRAKEN_FUTURES",
        "evidence_class": EvidenceClass.FIRST_PARTY_EXCHANGE,
        "semantic_class": SemanticEquivalence.EXACT_EQUIVALENT,
        "independence_group_id": "kraken",
        "independence_class": IndependenceClass.INDEPENDENT_VENUES,
    }
    payload.update(overrides)
    return SourceCandidate(**payload)  # type: ignore[arg-type]


def test_all_seven_frozen_config_files_exist() -> None:
    for name in CONFIG_FILENAMES:
        assert (CONFIG_DIR / name).is_file(), name


def test_the_bundle_loads_every_policy_family() -> None:
    bundle = load_policy_bundle(CONFIG_DIR)
    assert bundle.synthetic is True
    assert len(bundle.quorum) == 4
    assert len(bundle.routes.historical) == 2
    assert len(bundle.routes.live) == 1
    assert bundle.quality.policy_version == "qp-1"
    assert bundle.recovery.policy_version == "rcv-1"


def test_pooling_is_at_least_as_strict_as_comparison() -> None:
    bundle = load_policy_bundle(CONFIG_DIR)
    uses = bundle.comparability["uses"]
    pooling = set(uses["pooling"])
    comparison = set(uses["comparison"])
    assert pooling <= comparison
    assert pooling == {"EXACT_EQUIVALENT"}


def test_a_missing_policy_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(PolicyConfigError):
        load_policy_bundle(tmp_path)


def test_a_non_synthetic_config_is_refused(tmp_path: Path) -> None:
    for name in CONFIG_FILENAMES:
        shutil.copy(CONFIG_DIR / name, tmp_path / name)
    target = tmp_path / "quality_policy.yaml"
    target.write_text(
        target.read_text(encoding="utf-8").replace(
            "synthetic: true", "synthetic: false"
        ),
        encoding="utf-8",
    )
    with pytest.raises(PolicyConfigError):
        load_policy_bundle(tmp_path)


def test_versions_name_every_carrier() -> None:
    bundle = load_policy_bundle(CONFIG_DIR)
    versions = bundle.versions(t1_generation="gen-synth-1", quorum_policy_id="q-liq-u0-strict")
    for carrier in CARRIERS:
        assert getattr(versions, carrier)


def test_an_unknown_quorum_policy_id_is_refused() -> None:
    bundle = load_policy_bundle(CONFIG_DIR)
    with pytest.raises(KeyError):
        bundle.versions(t1_generation="gen-synth-1", quorum_policy_id="q-nope")


def test_a_changed_generation_invalidates_an_exact_match_otherwise_holds() -> None:
    bundle = load_policy_bundle(CONFIG_DIR)
    cached = bundle.versions(t1_generation="gen-synth-1", quorum_policy_id="q-liq-u0-strict")
    same = bundle.versions(t1_generation="gen-synth-1", quorum_policy_id="q-liq-u0-strict")
    assert cache_is_valid(cached, same) is True
    newer = bundle.versions(t1_generation="gen-synth-2", quorum_policy_id="q-liq-u0-strict")
    assert cache_is_valid(cached, newer) is False
    assert invalidated_carriers(cached, newer) == ("t1_generation",)


def test_a_decision_carries_the_bundle_versions(build) -> None:
    bundle = load_policy_bundle(CONFIG_DIR)
    versions = bundle.versions(t1_generation="gen-synth-1", quorum_policy_id="q-liq-u0-strict")
    policy = bundle.quorum_policy("q-liq-u0-strict")
    result = evaluate_quorum(
        policy,
        (
            _candidate(),
            _candidate(
                source_id="GATE_LIQ",
                provider_id="GATE_FUTURES",
                venue_id="GATE_FUTURES",
                independence_group_id="gate",
            ),
        ),
        scope=build.scope(),
        versions=versions,
    )
    assert result.versions == versions
    assert result.quorum_met is True


def test_all_five_carriers_are_required(build) -> None:
    with pytest.raises(ValidationError):
        DecisionVersions(
            quality_policy_version="qp-1",
            dependency_graph_version="dg-1",
            comparability_registry_version="cr-1",
            t1_generation="gen-synth-1",
        )
