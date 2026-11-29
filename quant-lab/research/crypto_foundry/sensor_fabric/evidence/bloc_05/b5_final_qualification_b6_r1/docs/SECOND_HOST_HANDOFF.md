# Second-host reproduction — portable, checksum-pinned handoff

**State:** `NOT_MEASURED` — recorded, not implied.
**Why:** one physical host was available to this lane. Two worktrees, two
temporary roots or two virtual environments on one machine are **not** a second
host, and none of them is reported as one.
**Assurance classification:** `SINGLE_HOST_MEASURED` — reproducible on this host
only. No cross-host claim is made anywhere in this package.

---

## 1. What must be reproduced

The accepted I22 slice: **T0→T1 golden replay + checksum evidence**, at the
accepted candidate. The 5,395-node canonical suite is **not** part of this
handoff and must not be re-run for it.

| Item | Pinned value |
|---|---|
| Candidate | `12298a610d8490f1f5272c8806015faec37c3af2` |
| Surface version | `b5-i22-golden-replay-3` |
| Replay digest (full) | `0bf26d3426763c8cca317ff99fc13ded75c09a0091b08f85391ac7b7be5846fd` |
| Replay digest (16) | `0bf26d3426763c8c` |
| Generation digest | `69dc824f1b3897a39b49048151515e50f3e05b24b8a76bfcf2e9ba038f2f6de6` |
| T1 record ids | `t1:7051adadb865af5c65ed92135463494b2fc9b08a55789bea247fbb0ce163b160`, `t1:d80128ebee35b4af091b4ba96884cbfdcf5b44ce3ad443f8e8bfd37c9a5c7ec1` |
| Records | 2 |
| Probe | `evidence/bloc_05/b5_final_closure_r5/probes/probe_i22_r5.py` |
| Expected controls | 18 PASS, I22-16 `NOT_MEASURED` (that control *is* the second host) |

## 2. Environment requirements

- A native Linux host (or an independent remote execution environment) — not a
  second checkout on this machine.
- Python 3.12, no inherited `PYTHONPATH`.
- The candidate worktree at `12298a610` (or a descendant whose `quant-lab/src`
  tree is byte-identical for the I22 surface).
- No network, no credentials, no paid resource.
- The prior probe module exported from the previously published probe
  (`probe_wave2.py`), because `probe_i22_r5.py` imports it by path.

## 3. Commands

```bash
export B5_WAVE2_LAB=/path/to/worktree-at-12298a610/quant-lab
export B5_PRIOR=/path/to/probe_wave2.py
export B5_OUT=/tmp/i22-second-host/results      # outside the checkout
mkdir -p "$B5_OUT"

python evidence/bloc_05/b5_final_closure_r5/probes/probe_i22_r5.py
echo "exit=$?"
```

## 4. Expected result

- 18 controls `PASS`; `I22-16` `NOT_MEASURED` (again, honestly — unless the
  operator runs *this* handoff on the second host, which is what would finally
  close it).
- Replay digest `0bf26d34…5846fd`, generation digest `69dc824f…f2f6de6`, two
  record ids as listed above.
- Byte-identical results under a permuted input replication: the full payload is
  canonicalised, and each native projection travels with its record id.

## 5. Hard constraints on the run

- Do not edit the probe, the fixtures or the assertions to make a red result
  green. A faithful red result is a valid outcome and must be reported as one.
- Do not re-run the canonical suite; that is Agent 1's lane and it is not the
  claim being reproduced here.
- Record the interpreter path, `python -V`, the exact commit, the raw output and
  the exit status in the second host's own receipt file.
- On a real second host, change `I22-16`'s observation only by *recording the
  measured facts*; the control's own assertion is that a second host is what it
  needs, not that it passed.

## 6. What this closes

Nothing yet. It converts "cross-host reproduction is unavailable" from an
unbounded gap into a single, pinned, runnable action with an exact expected
digest — which is the most this lane can honestly deliver from one machine.
