"""Bloc 6 governance scope manifest -- the exact-file grant for the quality plane.

SENSOR-B6-GOVERNANCE-CLOSURE-R1 (operator directive
``AUTHORIZE_B6_PROSPECTIVE_SCOPE_RECONCILIATION_AND_BOUNDED_REPAIR``) reconciles
the live Bloc 5 scope audits with the authorized Bloc 6 additions.  Those audits
exist to prove "nothing outside the checkpoint's grant changed", and a later
authorized checkpoint is exactly such a change.  Each audit therefore gains one
disjunct -- membership in this manifest -- and keeps every predicate it had.

The grant is EXACT FILE: membership is equality, never a prefix and never a
glob.  A module dropped into ``quality/`` after this checkpoint, a ``.bak``
sibling of an admitted file, or a new YAML in ``config/crypto_sensor_fabric/``
is still refused.  The manifest sits in the package it governs because that
package is itself inside an authorized root, and because every consumer -- the
six amended audits, the two evidence producers and the admission controls --
must read the same bytes or the grant could drift between them.

This module carries no vocabulary and computes no quality decision: it is
governance data.  ``test_b6_scope_admission_controls.py`` independently derives
the paths Bloc 6 added and fails if this set differs from them by one entry.

OFFLINE.  No network, no wall clock, no filesystem access.
"""

from __future__ import annotations

#: The four path roots the Bloc 6 directive authorizes, quant-lab-relative.
B6_AUTHORIZED_ROOTS = (
    "src/crypto_sensor_fabric/quality/",
    "config/crypto_sensor_fabric/",
    "tests/crypto_sensor_fabric/quality/",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/",
)

#: Every file Bloc 6 added, quant-lab-relative and sorted.  Exact paths only.
B6_AUTHORIZED_PATHS = frozenset(
    {
    "config/crypto_sensor_fabric/comparability_policy.yaml",
    "config/crypto_sensor_fabric/failover_routes.yaml",
    "config/crypto_sensor_fabric/quality_policy.yaml",
    "config/crypto_sensor_fabric/quorum_policy.yaml",
    "config/crypto_sensor_fabric/recovery_policy.yaml",
    "config/crypto_sensor_fabric/redundancy_policy.yaml",
    "config/crypto_sensor_fabric/source_dependencies.yaml",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/BLOC_06_VALIDATION.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/T2_eligibility_summary.csv",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_health_closure_r1/docs/01_HEALTH_CORRECTION.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_health_closure_r1/docs/02_CANONICAL_RECOLLECTION.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_health_closure_r1/docs/03_BOUNDED_LIMITATIONS.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_health_closure_r1/docs/04_RATIFICATION_PACKAGE.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_health_closure_r1/docs/05_HANDOFF_PROTOCOL.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_i16_final_closure/docs/01_PUBLICATION_AND_CANDIDATE.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_i16_final_closure/docs/02_I16_ELIGIBILITY_BOUNDARY.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_i16_final_closure/docs/03_GENERATION_VERIFICATION_AND_MEMBERSHIP.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_i16_final_closure/docs/04_CONTROLS_AND_CANONICAL_EVIDENCE.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_i16_final_closure/docs/05_LIMITATIONS_AND_FREEZE.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_repair_r3_acceptance/docs/01_REPAIR_MANIFEST.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_repair_r3_acceptance/docs/02_CANONICAL_REGRESSION.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_repair_r3_acceptance/docs/03_SHA256_INVENTORY.txt",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_repair_r3_acceptance/docs/04_LIMITATIONS_AND_RESIDUALS.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_repair_r3_final_handoff/docs/01_PUBLICATION_AND_EVIDENCE_HANDOFF.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_repair_r3_final_handoff/docs/02_GATE_POLICY_CLARIFICATION.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_repair_r3_final_handoff/docs/03_GENERATION_AND_AUTHORITY_BINDING.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_repair_r3_final_handoff/docs/04_PUBLICATION_RECONCILIATION.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_repair_r3_final_handoff/docs/05_EVIDENCE_HANDOFF_AND_FREEZE.md",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/blocked_windows.csv",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/degraded_windows.csv",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/dependency_graph_summary.csv",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/disagreement_summary.csv",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/failover_scenarios.csv",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/provider_health_summary.csv",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/quorum_matrix.csv",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_06/sensor_health_summary.csv",
    "src/crypto_sensor_fabric/quality/__init__.py",
    "src/crypto_sensor_fabric/quality/comparability.py",
    "src/crypto_sensor_fabric/quality/dependencies.py",
    "src/crypto_sensor_fabric/quality/disagreement.py",
    "src/crypto_sensor_fabric/quality/enums.py",
    "src/crypto_sensor_fabric/quality/evidence.py",
    "src/crypto_sensor_fabric/quality/expectations.py",
    "src/crypto_sensor_fabric/quality/failover.py",
    "src/crypto_sensor_fabric/quality/feed_health.py",
    "src/crypto_sensor_fabric/quality/freshness.py",
    "src/crypto_sensor_fabric/quality/gap_detection.py",
    "src/crypto_sensor_fabric/quality/models.py",
    "src/crypto_sensor_fabric/quality/observation_health.py",
    "src/crypto_sensor_fabric/quality/operating_mode.py",
    "src/crypto_sensor_fabric/quality/policy.py",
    "src/crypto_sensor_fabric/quality/provider_health.py",
    "src/crypto_sensor_fabric/quality/quarantine.py",
    "src/crypto_sensor_fabric/quality/quorum.py",
    "src/crypto_sensor_fabric/quality/reconciliation.py",
    "src/crypto_sensor_fabric/quality/recovery.py",
    "src/crypto_sensor_fabric/quality/routing.py",
    "src/crypto_sensor_fabric/quality/scope.py",
    "src/crypto_sensor_fabric/quality/scoring.py",
    "tests/crypto_sensor_fabric/quality/conftest.py",
    "tests/crypto_sensor_fabric/quality/generate_evidence.py",
    "tests/crypto_sensor_fabric/quality/test_b6_scope_admission_controls.py",
    "tests/crypto_sensor_fabric/quality/test_comparability.py",
    "tests/crypto_sensor_fabric/quality/test_dependencies.py",
    "tests/crypto_sensor_fabric/quality/test_disagreement.py",
    "tests/crypto_sensor_fabric/quality/test_end_to_end_quality.py",
    "tests/crypto_sensor_fabric/quality/test_failover.py",
    "tests/crypto_sensor_fabric/quality/test_feed_health.py",
    "tests/crypto_sensor_fabric/quality/test_freshness.py",
    "tests/crypto_sensor_fabric/quality/test_gap_detection.py",
    "tests/crypto_sensor_fabric/quality/test_models.py",
    "tests/crypto_sensor_fabric/quality/test_observation_health.py",
    "tests/crypto_sensor_fabric/quality/test_operating_modes.py",
    "tests/crypto_sensor_fabric/quality/test_provider_health.py",
    "tests/crypto_sensor_fabric/quality/test_quality_lineage.py",
    "tests/crypto_sensor_fabric/quality/test_quarantine.py",
    "tests/crypto_sensor_fabric/quality/test_quorum.py",
    "tests/crypto_sensor_fabric/quality/test_reconciliation.py",
    "tests/crypto_sensor_fabric/quality/test_recovery.py",
    "tests/crypto_sensor_fabric/quality/test_routing.py",
    "tests/crypto_sensor_fabric/quality/test_scoring.py",
    }
)

#: The same grant repo-relative, for consumers whose ``git`` runs from the
#: repository root and whose diff headers carry the ``quant-lab/`` prefix.
B6_AUTHORIZED_REPO_PATHS = frozenset(
    "quant-lab/" + path for path in B6_AUTHORIZED_PATHS
)

#: The seven Bloc 6 configuration files, quant-lab-relative.  Split out because
#: the sealed-configuration rows must name exactly these and nothing else.
B6_CONFIG_PATHS = frozenset(
    path
    for path in B6_AUTHORIZED_PATHS
    if path.startswith("config/crypto_sensor_fabric/")
)

#: The same seven, repo-relative.
B6_CONFIG_REPO_PATHS = frozenset(
    "quant-lab/" + path for path in B6_CONFIG_PATHS
)


def admits(path: str) -> bool:
    """True only for an exact Bloc 6 file, quant-lab-relative."""
    return path in B6_AUTHORIZED_PATHS


def admits_repo(path: str) -> bool:
    """True only for an exact Bloc 6 file, repo-relative."""
    return path in B6_AUTHORIZED_REPO_PATHS


def within_authorized_roots(path: str) -> bool:
    """True if the path merely SITS under an authorized root.

    Deliberately weaker than :func:`admits`: this answers "is this inside the
    Bloc 6 territory", which bounds the manifest, while admission answers "is
    this a file Bloc 6 actually added".  No audit admits on this predicate.
    """
    return path.startswith(B6_AUTHORIZED_ROOTS)


__all__ = [
    "B6_AUTHORIZED_PATHS",
    "B6_AUTHORIZED_REPO_PATHS",
    "B6_AUTHORIZED_ROOTS",
    "B6_CONFIG_PATHS",
    "B6_CONFIG_REPO_PATHS",
    "admits",
    "admits_repo",
    "within_authorized_roots",
]
