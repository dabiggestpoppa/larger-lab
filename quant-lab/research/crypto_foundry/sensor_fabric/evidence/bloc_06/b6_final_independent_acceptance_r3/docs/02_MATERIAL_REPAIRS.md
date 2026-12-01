# 02 — The six material repairs: reattack status

SECOND-AGENT TECHNICAL AUDIT — NOT ORGANIZATIONALLY INDEPENDENT

## 1. The repair candidate is not published

Mission Task 2 requires each **actual published repair candidate** to be pinned
and re-attacked. As of this audit there is no such candidate anywhere reachable:

| Discovery surface | Result |
| --- | --- |
| `origin/agent/crypto-sensor-fabric-b6-master-r1` | `f937a7e4e` — equals the publication; its source tree equals `1324c8514` (governance only) |
| Every other remote head (124) | none descends from `1324c8514` or `f937a7e4e` except the publication branch |
| Open PR refs (34) | all older; none carries a Bloc 6 quality-plane repair |
| Local branches and reflogs | none |
| Unreachable commits (`git fsck`) | newest is an unrelated I5 amendment from 19:06; no quality-plane repair |

`f937a7e4e` changes **no source, test or configuration byte** relative to the
governance-tested candidate: it publishes the validation report. No repair commit
is hidden inside either pin.

**Consequence:** the repaired behaviour is `NOT_MEASURED`. Nothing in this
package can be read as evidence that any of the six findings is fixed.

## 2. The counterexamples are preserved and still fail at the latest publication

The R2 counterexamples and their expected outputs were imported unmodified from
`evidence/bloc_06/b6_r2_independent_acceptance/probe/` and re-executed against a
clean checkout of `f937a7e4e` (`results/02_repair_reattack.json`, 100 controls
executed, no group errored).

| Control | Expected (preserved) | Production at `f937a7e4e` | Verdict |
| --- | --- | --- | --- |
| `I16-03` foreign generation | `accepted: false` | `accepted: true`, `generation_id=gen-foreign-9` vs `versions.t1_generation=gen-synth-1`, reason `T1_GENERATION_VERIFIED` | **DISAGREE** |
| `I16-04` unbound admission | admission is `token or verified generation record` | `admitted: bool = True`, `verified_against: nothing`, output labelled synthetic | **DISAGREE** |
| `I11-02` quarantined axes | replay/time/identity/semantic each `UNUSABLE`, relevant gate `FAIL` | all four gates `PASS`; only `integrity` `FAIL`; statuses GOOD/HIGH/GOOD | **DISAGREE** |
| `I09-03` incompatible observation | `SEMANTIC_MISMATCH`, eligible `[OBS-A]`, no numeric ops | `ALIGNED`, eligible `[OBS-A, OBS-Z]`, no numeric ops | **DISAGREE** |
| `I04-03` feed vs provider | feed of a `PROVIDER_DOWN` provider is `not HEALTHY` | `HEALTHY` (stale feed correctly `STALE`) | **DISAGREE** |
| `I13-08` healthy redundancy | a healthy fallback is not degradation; preferred-only `FULL` | `DEGRADED_REDUNDANT`, reason `PARTIAL_COVERAGE`; preferred-only `FULL` | **DISAGREE** |

All six remain open at the latest production publication. The 100-control profile
reproduces the R2 result exactly (76 AGREE, 4 AGREE_DIFFERENT_ERROR_TYPE, 1
AGREE_DIAGNOSED_INTERFACE, 11 DISAGREE, 3 DISAGREE_DIAGNOSED_INTERFACE, 4
UNSUPPORTED_INTERFACE, 1 FROZEN_CONTRACT_LIMITATION), which is the fidelity check
on the harness: a repaired candidate would move exactly the six rows above.

## 3. Adjacent controls

Positive controls around each repair were re-executed and still pass, so a future
repair must not disturb them:

| Adjacent positive controls | State at `f937a7e4e` |
| --- | --- |
| `I16-01`, `I16-02` — admitted vs unadmitted, stale/mutated/blocked rows | AGREE |
| `I09-01`, `I09-02`, `I09-04` — aligned set, unit/time refusal, corroboration-only | AGREE |
| `I11-01`, `I11-03`, `I11-04`, `I11-05` — 12 dimensions / 6 gates, non-compensation, status ordering | AGREE |
| `I04-01`, `I04-02`, `I04-04` — provider-down vs sensor health, degraded vs blocked, layering | AGREE |
| `I13-01`…`I13-07` — selection order, venue identity, downgrade refusal, identity-preserving failover | AGREE |

The three adjacent bounded-debt items named in the mission are **also not
repaired**, because no repair exists to test:

| Item | State at `f937a7e4e` |
| --- | --- |
| `I07-01` RX/quorum — ambiguity coexists with a met quorum | `DISAGREE_DIAGNOSED_INTERFACE`: label `RX_DEPENDENCY_AMBIGUOUS` beside `quorum_met=True`; full-mode assertion still passes at `I12-01` |
| `I07-04` single-source research-only | `DISAGREE`: a one-independent-source U2 set meets quorum; no `R1_SINGLE_SOURCE_RESEARCH_ONLY` rule exists; mode lands `RESEARCH_ONLY` through a failed gate |
| `I19-01` whitespace identity | `DISAGREE`: `SourceCandidate.source_id="   "` is still accepted (`min_length=1`) |

No reference-oracle pass is counted as production agreement anywhere: the oracle
was not re-run in this task, and every row above is a production observation.

## 4. What closes Task 2

1. Publish the six repairs as commits on a named branch.
2. Record, per repair, the commit and the touched modules.
3. Re-run `probes/probe_repairs.py --candidate <clean checkout> --r2
   evidence/bloc_06/b6_r2_independent_acceptance --label <commit>`.
4. Accept a repair only when its material row reads `AGREE` **and** the adjacent
   positives above remain `AGREE`.
5. For `I16-04`, an interface change is expected: if `admitted:` is replaced by
   an authority object, the probe must be adapted to exercise the new interface
   while keeping the expected output (“token or verified generation record”) — an
   unchanged boolean parameter cannot satisfy the law.

The harness is committed with the package so the reattack is a single command.
