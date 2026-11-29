"""SENSOR-B5-I19 - canonical T1 query boundary (``bloc_05/05`` sections 18-19).

    result = query_t1(
        T1Query(
            generation_id="gen-1",
            sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
            providers=("BINANCE_USDM",),
            revision_mode=QueryRevisionMode.AS_KNOWN_THEN,
            knowledge_cutoff=datetime(2026, 3, 1, tzinfo=timezone.utc),
        ),
        generations=writer,
    )

The boundary is the ONLY supported read path, and it is deliberately narrow:

* every ambiguous dimension is a required argument, so nothing is chosen for the
  caller (generation, family, revision mode, cutoff, quality, coverage, lineage);
* point-in-time visibility is enforced on market availability, so a later
  correction cannot enter an earlier cutoff;
* a scope with no row yields a TYPED absence, never a zero and never another
  provider's or generation's row;
* a requested field must exist on the family's canonical record, so no
  unauthorized semantic field can be projected;
* replay eligibility cannot be granted while the deferred
  ``REPLAY_EVIDENCE_RECORD_BINDING_V1`` contract is unestablished: the query
  terminates in ``INTEGRATION_REQUIRED``.

``query_t1`` confers no provider authority, opens no approval manifest and
changes no state: it reads a verified generation and reports what is there.
"""

from __future__ import annotations

from .boundary import CANONICAL_QUERY_VERSION, query_t1
from .models import (
    ABSENCE_REASONS,
    EXCLUSION_REASONS,
    CoverageRequirement,
    QualityMinimum,
    QueryAbsence,
    QueryRecordExclusion,
    QueryRefusal,
    QueryRevisionMode,
    T1Query,
    T1QueryResult,
    T1QueryRow,
)

__all__ = [
    "ABSENCE_REASONS",
    "CANONICAL_QUERY_VERSION",
    "EXCLUSION_REASONS",
    "CoverageRequirement",
    "QualityMinimum",
    "QueryAbsence",
    "QueryRecordExclusion",
    "QueryRefusal",
    "QueryRevisionMode",
    "T1Query",
    "T1QueryResult",
    "T1QueryRow",
    "query_t1",
]
