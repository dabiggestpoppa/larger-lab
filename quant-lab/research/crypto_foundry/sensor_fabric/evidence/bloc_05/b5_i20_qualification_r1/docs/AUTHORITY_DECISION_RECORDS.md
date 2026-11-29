# B5 replay and custody authority — decision records

**Status: `UNSIGNED`. Nothing here is granted.**

Label: `SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT`.
Machine-readable twin: `results/06_authority_records.json`.

Ten decisions are required before an I23 certification can exist. Each record
states exactly **what is authorized**, **what remains prohibited**, and **which
single missing detail** blocks it. No operator identity, signature, store id,
legal entity or manifest root is written by this document. A blank cell is the
finding, not an oversight.

---

## How to read a record

```
AUTH-nn  subject
  authorizes : the only thing the grant permits
  prohibits  : what stays forbidden even after the grant
  needs      : the exact detail the operator must supply
  value      : <blank> — this lane does not invent it
```

---

## AUTH-01 — Evidence replay binding schema version

* **Authorizes:** replay of evidence bound to one named schema version.
* **Prohibits:** any other version, any implicit upgrade, any `latest` alias, any
  version discovered at read time.
* **Needs:** the exact schema version string.
* **Note:** the shipped admission set is empty, so every replay still refuses.

## AUTH-02 — Eligible record kinds and unsupported families

* **Authorizes:** the enumerated record kinds a replay may admit.
* **Prohibits:** every family outside the list — including, on the current
  corpus, the Deribit board summary, which is metadata and not a sensor family.
* **Needs:** the operator's enumerated kind list.
* **Candidate set:** the eight families measured here — OI, funding, book
  snapshot, book metric, trade, liquidation, positioning, basis.

## AUTH-03 — Evidence producer and provenance requirements

* **Authorizes:** records bearing the named producer identity and the required
  provenance chain.
* **Prohibits:** unattributed records, and any producer ratifying its own
  evidence.
* **Needs:** producer identity plus the mandatory provenance fields (source URL,
  request parameters, retrieval instant, byte digest).

## AUTH-04 — Custody source identity

* **Authorizes:** reading evidence bytes from the named custody source.
* **Prohibits:** any other store — including a re-downloaded copy of the same
  endpoint, which is a different artefact even when the fields match.
* **Needs:** which stores are admissible.
* **Blocking detail:** this corpus is split across **two** external stores
  (`b5r2` 13 payloads, `b5-wave3-i20` 6) plus **one** in-repo fixture. The
  operator must name which are admissible, or the split itself must be ratified.

## AUTH-05 — Store identity

* **Authorizes:** the object-store or filesystem namespace holding evidence.
* **Prohibits:** writes, and any namespace not named.
* **Needs:** the store identifier.

## AUTH-06 — Operating entity

* **Authorizes:** attribution of custody to one legal entity.
* **Prohibits:** attribution to any other entity.
* **Needs:** the entity name.

## AUTH-07 — Provider and record-kind scope

* **Authorizes:** the named venues crossed with the AUTH-02 kinds.
* **Prohibits:** venues or kinds outside the list.
* **Needs:** the provider list.
* **Measured set:** OKX, Deribit, Gate (futures and delivery), Kraken.

## AUTH-08 — Manifest root

* **Authorizes:** resolving artefacts against exactly one root.
* **Prohibits:** a second root, relative escapes, and any manifest change.
* **Needs:** the root and its digest.
* **Note:** no manifest exists and none is changed by this lane; the root is the
  operator's choice, not the verifier's.

## AUTH-09 — Validity and revocation

* **Authorizes:** use inside the validity window and outside any revocation.
* **Prohibits:** use after expiry or after revocation, and revocation without a
  recorded channel.
* **Needs:** the window plus the revocation channel and its check cadence.

## AUTH-10 — Unit methodology version

* **Authorizes:** `b5-i08-units-2`, or a named alternative, at the admitted tiers.
* **Prohibits:** any unadmitted methodology — including tier B multipliers
  without the tier A readings that license them, and any derived USD value while
  tier D is blocked.
* **Needs:** the operator's decision on
  `docs/NATIVE_UNIT_METHODOLOGY_PROPOSAL.md`.

---

## Status summary

| Record | Subject | Granted |
|---|---|---|
| AUTH-01 | replay binding schema version | no |
| AUTH-02 | eligible record kinds | no |
| AUTH-03 | producer and provenance | no |
| AUTH-04 | custody source identity | no |
| AUTH-05 | store identity | no |
| AUTH-06 | operating entity | no |
| AUTH-07 | provider and record-kind scope | no |
| AUTH-08 | manifest root | no |
| AUTH-09 | validity and revocation | no |
| AUTH-10 | unit methodology version | no |

**0 of 10 granted.**

---

## Anti-fabrication statement

The following were deliberately left blank because inventing any of them would
convert this package from evidence into a forged grant:

* operator identity and signature,
* store identifiers and operating entity,
* manifest root and its digest,
* validity window and revocation channel,
* any schema version or record-kind list,
* any methodology admission.

This lane can state, with evidence, what a decision would have to say. It cannot
say that the decision was made.
