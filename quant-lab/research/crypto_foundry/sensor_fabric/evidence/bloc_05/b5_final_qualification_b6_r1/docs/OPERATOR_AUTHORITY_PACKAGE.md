# Operator authority package — what exists, what is proposed, what cannot be signed

**Label:** `SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT`
**Read from:** `12298a610d8490f1f5272c8806015faec37c3af2` (source, not memory)
**Signed records:** **0**. **Grants:** **0**.

This package exists so an operator can see the difference between *a list they
could sign* and *a mechanism the code actually implements*. A signature cannot
manufacture implementation support.

---

## 1. Schema identifiers the code already establishes

| Identifier | Constant | Module | Admission set |
|---|---|---|---|
| `b5-replay-evidence-record-binding-2` | `REPLAY_BINDING_SCHEMA_VERSION` | `normalization/consumer/replay_binding.py` | `OPERATOR_ADMITTED_BINDING_VERSIONS` = **∅** |
| `b5-operator-custody-source-authority-1` | `OPERATOR_CUSTODY_SOURCE_AUTHORITY_VERSION` | `normalization/consumer/custody_source_authority.py` | `ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS` = **∅** |
| `b5-i09p2a-1` | `TRUSTED_MANIFEST_SCHEMA_VERSION` | `normalization/authority/__init__.py` | manifest `artifacts == {}` |

Both admission sets are **code constants**. An operator record that parses and
binds every identity axis still reports `INTEGRATION_REQUIRED` until an
operator-approved code change adds its digest.

## 2. Record kinds the implementation supports

```text
replay_binding._RECORD_KINDS:
    MECHANICAL_TRADE       -> TRADE
    MECHANICAL_LIQUIDATION -> LIQUIDATION

custody_authority.SUPPORTED_RECORD_KINDS = ("TRADE", "LIQUIDATION")
```

`CustodySourceAuthorityRecord._grant_laws` refuses any other kind outright. So
**two** of the eight measured sensor families are replay-bindable today.

**Proposed future kinds** (require a separately authorized code change):
`OPEN_INTEREST`, `FUNDING`, `BOOK_SNAPSHOT`, `BOOK_METRIC`, `BASIS`,
`POSITIONING`, `REVISION`, `SUMMARY_METADATA`.

## 3. Evidence stores, entity, producer

| Store | Path | Payloads |
|---|---|---|
| `b5r2_raw` | `C:\\tmp\\b5r2\\raw` | 13 |
| `b5wave3_i20_raw` | `C:\\tmp\\b5-wave3-i20\\raw` | 6 |
| `in_repo_fixture` | `bloc_05/b5_final_acceptance_r1/fixtures` | 1 |

**Operating entity:** not named here — an operator field, not an engineering one.
**Producer identity:** not asserted. A binding needs `producer_id`,
`producer_version` and an `evidence_chain_digest` derived from the record's own
lineage; raw T0 bytes carry none of these.

## 4. Manifest root, validity, revocation

| Item | Value |
|---|---|
| Root path | `config/crypto_sensor_fabric/provider_semantics/approval_manifest.json` |
| Root digest | `3d707c59fbf1fe96f28b2080811a0da189d2ad5c2859c97faa01a367c7042654` |
| Approved artifacts | **0** |
| Grant validity | `valid_from`, `valid_until` (nullable), `revoked` |
| Approval validity | `approved_at`, `available_at`, `available_at_instant`, `valid_until`, `revoked_approval_ids` |
| Refusals | `NOT_YET_VALID`, `EXPIRED`, `REVOKED`, `MANIFEST_ROOT_MISMATCH`, `AMBIGUOUS_SOURCE_RECORD` |

A grant issued under this root can bind no artifact, because the root approves
none.

## 5. Exact mismatches between a proposable scope and the code

| Id | If the operator signs… | The code supports | Effect |
|---|---|---|---|
| **MISMATCH-01** | all eight families replay-bindable | `TRADE`, `LIQUIDATION` | six families bind nothing; the grant is refused at record construction |
| **MISMATCH-02** | one custody source for the corpus | one `store_id` + one `operating_entity` | three stores cannot be covered by one grant (`STORE_MISMATCH`) |
| **MISMATCH-03** | the 20 raw captures as the bound records | `record_id`, `record_kind`, `artifact_evidence_digest`, `source_revision_id`, `knowledge_cutoff`, producer provenance | raw T0 has no T1 identity or producer chain → not bindable at all; bind T1 rows instead |
| **MISMATCH-04** | a signature is enough to activate admission | empty code constants | the record still reports `INTEGRATION_REQUIRED`; the signature alone admits nothing |

## 6. What the operator actually has to do

1. name the record kinds the code supports — **or authorize the code change first**;
2. issue **one custody source record per store**, or consolidate the stores;
3. bind **T1 rows**, not raw T0 captures;
4. publish a manifest whose root approves the artifacts the grants name;
5. state operating entity, validity window and revocation channel;
6. decide `b5-i08-units-2` (or a named alternative) separately from the above.

Items 1–5 do not admit a unit; item 6 does not admit a record. The lane keeps them
apart deliberately.
