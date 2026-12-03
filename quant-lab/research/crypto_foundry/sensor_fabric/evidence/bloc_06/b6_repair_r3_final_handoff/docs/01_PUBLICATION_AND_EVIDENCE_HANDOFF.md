# Publication and evidence handoff

Mission: `SENSOR-B6-REPAIR-R3-FINAL-HANDOFF`, sections 1, 2 and 6.

## 1. Remote publication

The branch and every repair commit were local-only before this mission: the
supervisory connector could not resolve the branch because it had **never been
pushed**. It was pushed without rewrite, squash or force, and the exact remote
reference was verified with `git ls-remote`.

```text
repository : https://github.com/dabiggestpoppa/larger-lab.git   (origin)
reference  : refs/heads/agent/crypto-sensor-fabric-b6-repair-r3
```

| Stage | `ls-remote` result |
| --- | --- |
| after the acceptance-package push | `56ebee773bd5a3ac391422444a38536c94dbad03` |
| after the gate-policy correction push | `51cca518ec92c3afde1fdecbcc5de9057219c07c` |

The repair ladder is preserved as seven distinct commits, each an ancestor of
the remote reference (`git merge-base --is-ancestor` verified for every one):

| Finding | Commit |
| --- | --- |
| R3 — I11 hard gates | `f0cb3442e61fee50ecd0c14b6a3ebe435d674a7a` |
| R4 — I09 reconciliation | `df6deed1aaec33a0958fa5aefc3183f41902059e` |
| R5 — I04 feed health | `07cd23bfa136b40bdd70c96a8e40832da71d64fe` |
| R6 — I13 routing | `d64f302a5f27bbf37891a81987d09a3dbcd72a30` |
| R1/R2 — I16 generation and authority | `e7bc01721351c9a2249814d55067e8371fd0fbe6` |
| Adjacent corrections — final tested candidate | `63c6355c4462813a720221ea1bf0e9fbb3490bf6` |
| Acceptance package | `56ebee773bd5a3ac391422444a38536c94dbad03` |
| Gate-policy correction | `51cca518ec92c3afde1fdecbcc5de9057219c07c` |

Base for the ladder: `f937a7e4ea2eaf87fe2f20874024ea06bdd24ad6`. The
governance baseline it carries (5,787 collected / 5,776 passed / 0 failed / 11
explained skips / `ANCHORED_COMPLETE` / `GREEN`) was not re-run or re-recovered.

## 2. Canonical bundle `b6-repair-r3-final3`

Absolute locations of the retained run, both verified byte-for-byte:

```text
primary  : C:/Users/wifik/Desktop/larger-lab/.worktrees/b6-repair/quant-lab/
           research/crypto_foundry/sensor_fabric/evidence/bloc_05/
           canonical_runs/b6-repair-r3-final3/
retained : C:/tmp/b6-repair-r3-final3-retained/     (copy outside the candidate
                                                     worktree, + SHA256SUMS.txt)
```

Candidate the bundle describes: `63c6355c4462813a720221ea1bf0e9fbb3490bf6`.

### Verified artifacts (all present, all hashes recomputed)

| Artifact | Bytes | SHA-256 |
| --- | --- | --- |
| `collection.json` | 822,866 | `07f0cd8c8719f0500d145afcc7c18fba3338937e81f35699aecc0ad358e8f052` |
| `evidence.json` | 3,467,629 | `8534e13e6a06789b9fd27273df2b1e3589e99cdb46a45c4a0dc7f02fe17e7430` |
| `guard_baseline.json` | 107,936 | `6315ace903a8eb164c0ae51c78aac3f415eabc5d1947a69cebe7f495e761c7da` |
| `junit_0.xml` | 1,008,059 | `0f332d6c26eda2fe4646d6c10a550ee861e0b474814783c1d957da326f218c5a` |
| `partition_0.json` | 843,040 | `d86cc7dda8e251d31d8c5db28c511c29bdaba953513e50eda510bd90db41e9a7` |
| `results_0.jsonl` | 3,639,976 | `12aa441f945d65c844ba901fa32f06420752a47d1294e51253dc8493f347c2a5` |

Six files, 9,889,506 bytes, zero mismatches against the digests published in
`03_SHA256_INVENTORY.txt`.

### Independently recomputed collection anchor

The anchor was not taken on trust. `canonical_runner._digest_node_ids` is
`sha256("\n".join(sorted(node_ids)))`; recomputed here against the bundle's own
node list:

```text
count  : 5800
digest : 7a19ecb7387aada4786eea802642139b098521060e2955fdaf5f8e923d6d046f
match  : true (5800 unique nodes, 0 duplicates)
```

### Anticipated accounting, confirmed from the artifacts

| Measure | Expected | Measured |
| --- | --- | --- |
| Collected / executed | 5,800 | 5,800 (JUnit `tests=5800`; anchor count 5800) |
| Passed | 5,789 | 5,789 |
| Failed | 0 | 0 |
| Errored | 0 | 0 |
| Skipped | 11 | 11 |
| Missing / extra / duplicate | 0 / 0 / 0 | 0 / 0 / 0 |
| Guarded paths restored | 11 | 11, `verified: true` |
| Verdict | `ANCHORED_COMPLETE` / `GREEN` | `COMPLETE` / `ANCHORED_COMPLETE` / `GREEN` |
| Worktree clean after | true | `clean_after: true`, no dirty paths, no untracked additions |

Supporting detail: `junit_0.xml` has one testsuite (`tests=5800 failures=0
errors=0 skipped=11`); the raw stream has 17,399 phase rows (17,387 `passed`,
11 `skipped`, 1 sentinel row with no outcome); the partition manifest is
partition 0 of 1 with `intended_count: 5800` over 266 whole files.

The 11 skips are the explained skips of the frozen suite and are unchanged from
the governance baseline.

### Original JUnit XML — location and digest

```text
location : .../evidence/bloc_05/canonical_runs/b6-repair-r3-final3/junit_0.xml
sha256   : 0f332d6c26eda2fe4646d6c10a550ee861e0b474814783c1d957da326f218c5a
```

It is retained, not merely named: the file is present in both locations above
and its digest matches. Serial execution (`--workers 1`) yields exactly one
partition and therefore one JUnit file.

## 3. Retention of the two incomplete attempts — corrected disclosure

`02_CANONICAL_REGRESSION.md` describes attempts `b6-repair-r3-final` and
`b6-repair-r3-final2` and says they "are retained as infrastructure evidence".
That statement is inaccurate about *disk retention*: neither bundle directory is
present under `canonical_runs/`. This note corrects the disclosure rather than
the historical document.

| Attempt | Disposition `evidence.json` would carry | Bundle retained? |
| --- | --- | --- |
| `b6-repair-r3-final` | `INCOMPLETE_INFRA` (operator deleted the bundle and restored guarded evidence mid-run; pytest exit 3, stream sentinel lost) | **No — discarded.** Only the prose disposition survives. |
| `b6-repair-r3-final2` | `INCOMPLETE_INFRA` (partition 0 exceeded a 900 s budget after 4,886 of 5,800 nodes; `errored: 1` is a truncated `call` phase, not a failing test) | **No — discarded.** Only the prose disposition survives. |
| `b6-repair-r3-final3` | `COMPLETE` / `ANCHORED_COMPLETE` / `GREEN` | Yes — both locations above, hashes verified |

Neither discarded attempt is reconstructed here, and neither is a test verdict:
their `INCOMPLETE_INFRA` dispositions are infrastructure outcomes, not evidence
of a red or green candidate.

## 4. Handoff package for Agent 2

Everything the independent reattack needs is in the table above; in the order
section 2 of the mission asks for:

1. **Independently recorded collection anchor** — `count 5800`, `digest
   7a19ecb7…d046f`, recomputed here from `collection.json`'s 5,800 node ids.
2. **Collection inventory** — `collection.json` (5,800 unique node ids,
   `collected_at 2026-12-01T01:30:22+00:00`, `exit_code 0`).
3. **Partition manifest** — `partition_0.json` (`index 0`, `intended_count
   5800`, 266 files, `intended_nodes` 5,800).
4. **Original raw execution stream** — `results_0.jsonl`, 17,399 rows.
5. **Original JUnit XML** — `junit_0.xml`, digest above.
6. **Guard baseline** — `guard_baseline.json` (snapshot of the guarded evidence
   tree taken before execution).
7. **Evidence receipt** — `evidence.json` (verdict, restoration, tree state).
8. **Complete SHA-256 inventory** — the six-row table, plus
   `C:/tmp/b6-repair-r3-final3-retained/SHA256SUMS.txt`.

The candidate to reattack is `63c6355c4462813a720221ea1bf0e9fbb3490bf6`, and the
one correction published after it is `51cca518e` (section 3 of
`02_GATE_POLICY_CLARIFICATION.md`); a reattack should cover both.
