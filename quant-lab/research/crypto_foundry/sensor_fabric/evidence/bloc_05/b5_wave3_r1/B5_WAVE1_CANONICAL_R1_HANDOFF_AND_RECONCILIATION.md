# Wave 1 canonical verification - handoff and exact node reconciliation

**Addendum to `evidence/bloc_05/b5_wave1_canonical_r1/`.**

The original package (`B5_WAVE1_CANONICAL_R1.json`) is preserved byte-for-byte.
This addendum supplies two things the supervisory handoff asked for: the exact
external artefacts Agent 2 needs, and the exact identity of the one-node
reconciliation that the original record attributed to a "collection-environment
difference". That attribution was wrong, and this file supersedes it. Nothing in
the original package is rewritten.

---

## 1. What Agent 2 receives

| Item | Path | SHA-256 |
|---|---|---|
| Evidence bundle (canonical JSON) | `b5_wave1_canonical_r1/B5_WAVE1_CANONICAL_R1_EVIDENCE.json` | `3947a28e7b49c5a38d359b835143abd9628bb41fb9954b443539023717dc7ba4` |
| Raw record stream (JSONL) | `b5_wave1_canonical_r1/B5_WAVE1_CANONICAL_R1_RECORDS.jsonl` | `fd6e9ad59a50b3c8260d8e24f02236e25458c8af855f3207a451fd69a4ff1cfb` |
| **External collection anchor** | `b5_wave1_canonical_r1/B5_WAVE1_CANONICAL_R1_COLLECTION_ANCHOR.json` | `c1bc26f2a962c8077a7e881f13aa6210a8ba22ae90d26349a196f3639c09c5af` |
| JUnit (external directory) | `C:/tmp/b5-wave1-canonical-r1/junit_0.xml` | `e7a7d51668c8ae35019768eabb2d39315cbe5247a5e162bcefaf2e2891abb99a` |
| Partition manifest (external) | `C:/tmp/b5-wave1-canonical-r1/partition_0.json` | `762104074b1e39c0ed8b69e2a328276d9496ae47257a0938b07e1d0890fdbbd0` |
| Guard baseline (external) | `C:/tmp/b5-wave1-canonical-r1/guard_baseline.json` | `e2cb40b5c4d3b73022408a7070c9bbbc45eee95ba9db8244d2d145dcfff1bcff` |

- **Universe:** 5,096 nodes, digest
  `33c374005beb663bd8ff43479bea157251ae961423f74c09b3f6c60fcb699d4c`.
- **Outcome:** 5,085 passed, 0 failed, 0 errored, 11 explained skips, 0 missing,
  0 extra, 0 duplicate executions; `ANCHORED_COMPLETE` / `GREEN`; restoration
  verified over 11 guarded paths; tree clean before and after.
- **Re-verification:** from a different worktree, `verify --expect-count 5096
  --expect-digest 33c37400... --require-anchor` returned exit 0 with
  `anchored: true`, `external_anchor_count: 5096`.

---

## 2. The exact one-node difference

P3's frozen anchor was **4,968** nodes / digest
`45c206d6771cf9fbb8f49525fa9dafa263a18a432c981f1d8dbfb8febd6b00c9` at
`66200f3cb`. Re-measuring P3's candidate here with the serial configuration
reproduced **both** the count and the digest exactly, so the anchor was sound and
the host is not the variable.

Set difference against the Wave 1 run's 5,096 node IDs:

```
only in P3 (4,968):   1 node
  quant-lab/tests/crypto_sensor_fabric/normalization/
  test_b5_i05_scope_audit.py::test_no_unauthorized_normalization_subpackage_exists[lineage]

only in Wave 1 (5,096): 129 nodes (the seven new Wave 1 test files)
```

**The node is a retired parametrization case, not a deleted test and not a host
effect.** The audit test still exists and is still collected; its
`@pytest.mark.parametrize` list of forbidden subpackages contained `"lineage"` at
P3. Wave 1 authorized the I16 `lineage/` package, and the same commit removed
`"lineage"` from that forbidden list:

```diff
-        # same disclosed removal on the same precedent.  Every other subpackage
-        # stays forbidden.
-        "lineage",
+        # same disclosed removal on the same precedent.  ``lineage`` was
+        # operator-authorized at Wave 1 (SENSOR-B5-P3-RATIFICATION-AND-SENSOR-
+        # WAVE1-R1, I16 preliminary) on that same precedent.  Every other
+        # subpackage stays forbidden.
```

### Why the earlier check missed it

Counting `def test_` occurrences per file shows **0** removed definitions, which
is why the original record concluded "no test definition removed" and then
reached for a host explanation. A parametrized case is generated, not written:
one `def` yields N node IDs, and removing one parameter removes one node while
the definition count is unchanged. The correct measurement is the node-ID set,
which is what this addendum compares. **A unchanged definition does not prove
identical collection.**

### The arithmetic, now exact

```
4,968  P3 frozen anchor (reproduced here, same digest)
   -1  retired "lineage" parametrization case
= 4,967  base universe measurable at the Wave 1 branch point
 +129  Wave 1 new-file nodes (I12 25, I13 12, I14 20, I15 20, I16 19, I21 17, audit 16)
= 5,096  the executed universe
```

No node was excluded, no expected count was adjusted to fit, and the run remains
anchored on the universe measured at the tested commit rather than on the
inherited 4,968.

---

## 3. Standing caveats

- A green canonical run over synthetic and provider-fixture evidence is a
  **regression** result. It closes no gate and confers no provider authority.
- The 11 skips are 9 POSIX/symlink/privilege controls and 2 opt-in controls
  (`SENSOR_POSTGRES_TEST_DSN`, `SENSOR_NETWORK_SMOKE`); no Wave 1 assertion is
  suppressed.
- Independent acceptance of Wave 1 remains Agent 2's, not this package's.
