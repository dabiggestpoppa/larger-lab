# B5_I08_UNITS_V1 - methodology decision package

**Status: `NOT_ADMITTED`. This package prepares an operator decision; it makes
none.**

Owner of the decision: **operator**. Producer: engineering. Deliverable target:
`B5_WAVE3_INTEGRATION_IMPLEMENTATION_DELIVERED` (implementation), not
`B5_WAVE3_ACCEPTED`.

---

## 1. What is being decided

`B5_I08_UNITS_V1` is the unit-methodology decision that would let a normalized
value carry a *declared, admitted* unit interpretation. The frozen I08 primitive
layer (`normalization/units`, `normalization/terms/conversion.py`) already
implements the arithmetic and the blocked-conversion refusals. What has **no
admission** is the methodology statement that says which provider field means
which unit, and under which conditions a derived USD figure may exist.

The PROVISIONAL methodology registry does not contain the entry, so:

- `oi_usd` (I12) stays **blocked**, not defaulted;
- rate-based USD conversions (I13) stay **blocked**;
- every value that would need it is reported with its blocked reason rather than
  a number.

This is the intended fail-closed state, not a bug. The `UNIT_GATE` remains
**OPEN**.

## 2. What already exists (evidence, not authority)

| Layer | State | Consequence |
|---|---|---|
| Unit primitives and dimensional arithmetic | implemented, tested | conversions can be computed and refused deterministically |
| `BLOCKED_CONVERSION` refusal surface | implemented | an unadmitted conversion yields a typed refusal, never a silent zero |
| Provider semantic mapping registry | mechanism implemented; rows are synthetic in tests | no provider row is authoritative |
| I20 golden fixtures | not authored here; unratified | no provider semantics claim is made |
| `B5_I08_UNITS_V1` methodology entry | **absent** | derived units are not admissible |

## 3. The decision options

**Option A - admit `B5_I08_UNITS_V1` as scoped.**
Admits the declared native units and the conversion rules for the fields the
methodology enumerates. Requires: the methodology text, the exact field list,
the provider-native unit table with evidence references, and the list of derived
fields that become computable (`oi_usd` first). Risk: admitting a field table
whose evidence is a single capture freezes a snapshot as a definition.

**Option B - admit a strict subset.**
Admit only fields whose native unit is documented as a pure scalar (contracts,
base asset, quote asset) and keep every USD-derived field blocked. Smaller
surface, later re-decision for `oi_usd`. This is the only option that can be
evidenced without a ratified I20 corpus.

**Option C - defer.**
Keep the current state: primitives implemented, nothing admitted, every derived
USD figure blocked with a typed reason. No capability is lost that is not already
blocked; I12 and I13 remain `READY_TO_IMPLEMENT_WITH_BLOCKS`.

## 4. What engineering recommends

**Option C now, Option B when the I20 corpus is ratified.** Rationale: the
mechanism is already fail-closed and correct; the missing input is evidentiary,
not architectural. Admitting a field table before a ratified fixture corpus would
make the first provider capture the definition of the field, which is exactly the
"capture proves an instant, not a meaning" limit this project has held
everywhere else.

## 5. Required controls before any admission

1. A methodology entry naming every field, unit and conversion rule.
2. A provider-native unit table, each row carrying an evidence reference.
3. A ratified I20 fixture proving at least one field per provider, linear and
   inverse.
4. The negative controls: an unknown unit refuses; a derived field whose
   methodology is unadmitted refuses; a provider row outside the table refuses;
   a conversion that changes dimension refuses.
5. Operator signature on the methodology version. No engineering artefact,
   flag, environment variable or test seam may stand in for it.

## 6. What this package deliberately does not do

- It does not admit `B5_I08_UNITS_V1`, in whole or in part.
- It does not edit the PROVISIONAL methodology registry.
- It does not compute or publish any USD-derived value.
- It does not claim provider documentation.
- It does not close `UNIT_GATE`.

## 7. Decision record (to be completed by the operator)

```
decision:            <A | B | C>
methodology_version: <version admitted, or NONE>
fields_admitted:     <list, or NONE>
decided_by:          <operator identity>
decided_at:          <instant>
notes:               <conditions, expiry, review date>
```

Until that block is filled and signed, the answer to "may a derived USD value
exist" is **no**, and the code says so with a typed refusal.
