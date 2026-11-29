"""Additive external-egress authority and provisioning (A-002 v1.1 §5, Option B).

P3 additive code only: no frozen P2 file is modified, no P2 PolicyAction is
added, and no P2 persistence or migration code is changed. Durable grant
persistence is deliberately NOT provided here — a separate operator-reviewed
migration/compatibility decision is required before live egress.

The default in-memory grant store supports deterministic offline tests but
is explicitly NOT a production trust root or durable authorization system.
"""

from qcae.core.external_egress.authority import (
    Grant,
    GrantStore,
    InMemoryGrantStore,
    TrustedExternalEgressAuthority,
)
from qcae.core.external_egress.budget import (
    BudgetCeiling,
    BudgetDimension,
    InMemoryRunBudgetOwner,
    ReserveError,
    RunBudgetReservation,
    allocate_quota,
)

__all__ = [
    "Grant",
    "GrantStore",
    "InMemoryGrantStore",
    "TrustedExternalEgressAuthority",
    "BudgetCeiling",
    "BudgetDimension",
    "InMemoryRunBudgetOwner",
    "ReserveError",
    "RunBudgetReservation",
    "allocate_quota",
]
