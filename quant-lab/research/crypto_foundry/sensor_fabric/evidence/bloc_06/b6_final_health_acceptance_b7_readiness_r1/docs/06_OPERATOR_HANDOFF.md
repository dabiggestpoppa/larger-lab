# Operator handoff — seven items

**Label:** SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT
**Stops at:** the operator decision boundary. Nothing below is requested by
engineering on its own authority.

1. **How to read this handoff.** Everything in this package is repo-local,
   synthetic, offline evidence. No provider was contacted, no generation was
   admitted, no manifest was activated, no Bloc 7 code was written, and the audit
   branch `agent/crypto-sensor-fabric-b6-final-r5` carries evidence only. The
   package is accepted against the governed candidate; it is not merged into it.

2. **The exact state of acceptance.** Independently closed: the six original
   findings (at `63c6355c4`), the four I16 residuals (at `7d75db25`), the PARTIAL
   gate correction, and the carried condition `I16-06b/health` (at `abddc569`,
   9/9 controls, 0 of 30 cells reproducing the baseline). The machine-readable
   disposition is `results/05_disposition.json`; the append-only correction of the
   one stale human-readable cell is `docs/00_ACCEPTANCE_RECORD.md` §11.

3. **What is still missing, and why it is not an implementation defect.** Real
   observation authority requires operator-supplied generation admission
   (`ADMITTED_GENERATION_DIGESTS` is empty by construction), provider terms, PIT
   evidence, approved unit methodology, replay admission and custody
   authorisation. Engineering cannot mint any of these, and none of them is a
   quality-plane bug.

4. **The success criterion.** This record is ready to grant
   `B6_FINAL_BOUNDED_ACCEPTANCE_B7_INDEPENDENT_READINESS_READY` only when the
   corrected candidate `abddc569` has its own anchored canonical execution,
   reconciled against the same 81-path governed tree, returning
   `ANCHORED_RECONCILED`. The previous run (5,876 nodes at `7d75db25`) cannot
   stand in for it: the correction changes production source and the node
   universe.

5. **The verification path, predetermined.** `probes/probe_repair_anchored.py`
   reconciles the retained bundle (identity, reconciler, provenance, governance,
   mirror) and `build_disposition.py` grants the target only if that returns
   `ANCHORED_RECONCILED`. `check_record_consistency.py` must stay green, so the
   human and machine dispositions cannot drift apart again.

6. **What may start on the operator's decision.** Under
   `OFFLINE_IMPLEMENTATION_ELIGIBLE`, the 11 directly offline mechanisms
   (`I01`–`I06`, `I15`–`I17`, `I22`, `I23`) may be written and tested against
   checked-in fixtures. The 8 provider-policy mechanisms (`I07`–`I14`) may be
   written but not exercised. The 4 quality-dependent mechanisms (`I18`–`I21`)
   become trustworthy only after the health correction is accepted *and* its
   canonical run lands. The 2 pilot/final checkpoints (`I24`, `I25`) additionally
   require the frozen pilot gate and real acquisition.

7. **What remains the operator's alone.** Provider authorization; rate and
   storage budgets on this machine; SOL/XRP as universe priorities (currently
   `UNMEASURED`, not admitted); whether to relax the pilot gate's "BTC + ETH + one
   alt" breadth given that ETH has exactly one verified instrument; admission of a
   real generation; and the final merge of any evidence branch into the governed
   candidate.
