"""Section 9: prospective governance audit of the audited candidate.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

Read-only: every fact comes from `git` against the pinned commits and from the
committed tree.  Nothing is amended, re-based, re-run in full or edited.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
from pathlib import Path

BASE = "15dbd38a00020ccfa0423bfe515650b42d350860"
PLANNING = "4bb677f9e0266f4dc48405181696019f359ae49f"
CANDIDATE = "6acccb765b179314a3cd1e9bd6110de8c39d0e4e"

#: The fourteen failing nodes the canonical run reported (§10), by module.
EXPECTED_FAILING_MODULES = (
    "test_b5_i05_scope_audit",
    "test_b5_i05_i06_replay_safety",
    "test_b5_i09_scope_audit",
    "test_b5_i09_semantics",
    "test_b5_i10_scope_audit",
    "test_b5_i11_scope_audit",
    "test_i11r2_binding_audit",
)

PROTECTED_EVIDENCE = (
    "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_05/BLOC_05_I06_SCOPE_AUDIT.json",
)


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    return result.stdout.strip()


def _static(node: ast.AST, env: dict[str, object]) -> object:
    """Evaluate a constant expression: literals, string concatenation, named constants."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return env.get(node.id)
    if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        return [_static(element, env) for element in node.elts]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _static(node.left, env)
        right = _static(node.right, env)
        if isinstance(left, str) and isinstance(right, str):
            return left + right
        if isinstance(left, (list, tuple)) and isinstance(right, (list, tuple)):
            return list(left) + list(right)
    raise ValueError(f"unsupported constant expression: {ast.dump(node)[:120]}")


def _allowed_prefixes(seal_path: Path) -> tuple[str, ...]:
    """Read ALLOWED_PREFIXES out of the seal WITHOUT executing the test module."""
    tree = ast.parse(seal_path.read_text(encoding="utf-8"))
    env: dict[str, object] = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        name = next(
            (target.id for target in node.targets if isinstance(target, ast.Name)), None
        )
        if name is None:
            continue
        try:
            env[name] = _static(node.value, env)
        except ValueError:
            continue
    value = env.get("ALLOWED_PREFIXES", ())
    return tuple(str(item) for item in value) if isinstance(value, (list, tuple)) else ()


def run(repo: Path, candidate_root: Path) -> dict:
    payload: dict[str, object] = {
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "9 prospective governance audit",
        "base": BASE,
        "planning_authority": PLANNING,
        "candidate": CANDIDATE,
    }

    tips = {
        "base": git(repo, "rev-parse", BASE),
        "planning": git(repo, "rev-parse", PLANNING),
        "candidate": git(repo, "rev-parse", CANDIDATE),
    }
    payload["commits_resolve"] = tips

    seal_files = sorted(
        str(path.relative_to(candidate_root)).replace("\\", "/")
        for path in (candidate_root / "quant-lab/tests").rglob("*scope_audit*.py")
    )
    seal_diff = git(repo, "diff", "--name-only", BASE, CANDIDATE, "--", *seal_files)
    payload["seal_files_examined"] = seal_files
    payload["seal_files_changed_since_base"] = [line for line in seal_diff.splitlines() if line]

    base_heads = {}
    for relative in seal_files:
        path = candidate_root / relative
        text = path.read_text(encoding="utf-8", errors="replace")
        base_heads[relative] = re.findall(
            r'([A-Z0-9_]*BASE[A-Z0-9_]*)\s*=\s*"([0-9a-f]{40})"', text
        )
    payload["historical_base_head_constants"] = base_heads
    payload["constants_still_resolve"] = {
        f"{name}={sha}": subprocess.run(
            ["git", "-C", str(repo), "cat-file", "-e", f"{sha}^{{commit}}"],
            capture_output=True,
            check=False,
        ).returncode
        == 0
        for constants in base_heads.values()
        for name, sha in constants
    }
    payload["seal_files_unmodified_since_base"] = not payload["seal_files_changed_since_base"]
    payload["historical_base_shas_retained"] = payload["seal_files_unmodified_since_base"]

    prefixes: dict[str, list[str]] = {}
    for relative in seal_files:
        prefixes[relative] = list(_allowed_prefixes(candidate_root / relative))
    bloc6_prefixes = [
        prefix
        for values in prefixes.values()
        for prefix in values
        if "quality" in prefix or "bloc_06" in prefix
    ]
    payload["allowed_prefixes_by_seal"] = {name: values for name, values in prefixes.items()}
    payload["bloc6_authorization_prefixes"] = bloc6_prefixes
    payload["bloc6_authorization_present"] = bool(bloc6_prefixes)

    src_diff = [
        line
        for line in git(repo, "diff", "--name-only", BASE, CANDIDATE, "--", "quant-lab/src").splitlines()
        if line
    ]
    outside_quality = [line for line in src_diff if "/quality/" not in line]
    config_diff = [
        line
        for line in git(
            repo, "diff", "--name-only", "--diff-filter=A", BASE, CANDIDATE, "--", "quant-lab/config"
        ).splitlines()
        if line
    ]
    config_modified = [
        line
        for line in git(
            repo,
            "diff",
            "--name-only",
            "--diff-filter=MD",
            BASE,
            CANDIDATE,
            "--",
            "quant-lab/config",
        ).splitlines()
        if line
    ]
    payload["protected_source"] = {
        "src_files_changed": len(src_diff),
        "outside_quality": outside_quality,
        "unchanged_outside_quality": not outside_quality,
        "config_files_added": config_diff,
        "config_files_modified_or_deleted": config_modified,
        "config_additions_are_the_seven": len(config_diff) == 7 and not config_modified,
    }

    evidence_diff = [
        line
        for line in git(
            repo,
            "diff",
            "--name-only",
            BASE,
            CANDIDATE,
            "--",
            "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_04",
            "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_05",
        ).splitlines()
        if line
    ]
    payload["protected_evidence"] = {
        "changed_since_base": evidence_diff,
        "restored": not evidence_diff,
        "note": (
            "the canonical run's generators rewrite twelve evidence files; at the audited "
            "commit none of them differs from the base, which is the restored state"
        ),
    }

    unauthorized = [
        "quant-lab/src/crypto_sensor_fabric/normalization/rogue.py",
        "quant-lab/src/crypto_sensor_fabric/quality/extra.py",
        "quant-lab/config/crypto_sensor_fabric/admission.yaml",
        "quant-lab/tests/crypto_sensor_fabric/normalization/test_rogue.py",
    ]
    prefix_values = tuple(prefix for values in prefixes.values() for prefix in values)
    payload["unauthorized_paths"] = {
        path: any(path.startswith(prefix) for prefix in prefix_values)
        for path in unauthorized
    }
    payload["unauthorized_still_refused"] = not any(payload["unauthorized_paths"].values())

    manifests = [
        "quant-lab/config/crypto_sensor_fabric/provider_semantics/approval_manifest.json",
        "quant-lab/config/crypto_sensor_fabric/methodology_registry.yaml",
    ]
    manifest_facts = {}
    for relative in manifests:
        path = candidate_root / relative
        text = path.read_text(encoding="utf-8", errors="replace")
        last = git(repo, "log", "-1", "--format=%H", CANDIDATE, "--", relative)
        ancestor = subprocess.run(
            ["git", "-C", str(repo), "merge-base", "--is-ancestor", last, BASE],
            capture_output=True,
            check=False,
        ).returncode
        manifest_facts[relative] = {
            "exists": path.is_file(),
            "last_commit": last,
            "unchanged_since_base": ancestor == 0,
            "bytes": len(text),
            "contains_operator_admission": "OPERATOR_ADMITTED" in text
            or "admitted: true" in text
            or "APPROVED" in text,
            "empty_artifact_set": '"artifacts": {}' in text,
        }
    payload["approval_and_methodology"] = manifest_facts

    quality_tests = sorted(
        (candidate_root / "quant-lab/tests/crypto_sensor_fabric/quality").glob("test_*.py")
    )
    skip_markers = {}
    for path in quality_tests:
        text = path.read_text(encoding="utf-8", errors="replace")
        skip_markers[path.name] = {
            "skip": len(re.findall(r"pytest\.mark\.skip", text)),
            "skipif": len(re.findall(r"skipif", text)),
            "xfail": len(re.findall(r"xfail", text)),
            "unconditional_pass": len(re.findall(r"^\s*pass\s*$", text, re.MULTILINE)),
        }
    payload["test_suppression"] = {
        "files": len(quality_tests),
        "markers": skip_markers,
        "broad_suppression": any(
            item["skip"] or item["skipif"] or item["xfail"] for item in skip_markers.values()
        ),
    }

    pyproject = (candidate_root / "pyproject.toml").read_text(encoding="utf-8", errors="replace")
    addopts = re.findall(r"addopts\s*=\s*\"([^\"]*)\"", pyproject)
    payload["pytest_configuration"] = {
        "addopts": addopts,
        "root_config_files": [
            name
            for name in ("pytest.ini", "tox.ini", "setup.cfg")
            if (candidate_root / name).is_file()
        ],
        "addopts_deselect_or_ignore": [
            option
            for option in addopts
            for token in option.split()
            if token.startswith(("--deselect", "--ignore", "-k"))
        ],
    }

    return payload


def amendment(repo: Path) -> dict:
    """Inspect a governance amendment that sits BEYOND the published pin.

    Read-only.  Nothing here is accepted: the published candidate is the pin, and
    a later commit on the same branch is reported as observed, with its exact diff
    shape, so the fact cannot be lost or silently adopted.
    """
    head = git(repo, "rev-parse", "agent/crypto-sensor-fabric-b6-master-r1")
    published = git(repo, "rev-parse", "origin/agent/crypto-sensor-fabric-b6-master-r1")
    if not head or head == CANDIDATE:
        return {"state": "NONE_BEYOND_PIN", "branch_tip": head}
    changed = [line for line in git(repo, "diff", "--name-only", CANDIDATE, head).splitlines() if line]
    src = [line for line in changed if line.startswith("quant-lab/src/")]
    seals = [line for line in changed if "scope_audit" in line or "replay_safety" in line]
    added = [
        line
        for line in git(repo, "diff", CANDIDATE, head, "--", *seals).splitlines()
        if line.startswith("+") and not line.startswith("+++")
    ]
    removed = [
        line
        for line in git(repo, "diff", CANDIDATE, head, "--", *seals).splitlines()
        if line.startswith("-") and not line.startswith("---")
    ]
    manifest_path = "quant-lab/src/crypto_sensor_fabric/quality/scope.py"
    manifest = (repo / manifest_path)
    manifest_at_head = git(repo, "show", f"{head}:{manifest_path}")
    return {
        "state": "PRESENT_BEYOND_PIN",
        "branch_tip": head,
        "published_pin": published,
        "tip_is_published": head == published,
        "subject": git(repo, "log", "-1", "--format=%s", head),
        "changed_files": len(changed),
        "changed_file_list": changed,
        "src_files_changed": src,
        "src_change_is_governance_manifest_only": src == [manifest_path],
        "seal_files_changed": seals,
        "added_lines_in_seals": len(added),
        "removed_lines_in_seals": removed,
        "seals_only_gained_disjuncts": not removed,
        "adds_exact_file_disjunct": any("B6_AUTHORIZED" in line for line in added),
        "manifest_exists_at_head": bool(manifest_at_head),
        "manifest_has_glob": "*" in manifest_at_head,
        "manifest_lines": len(manifest_at_head.splitlines()),
        "manifest_missing_at_worktree": not manifest.is_file(),
        "historical_base_shas_still_referenced": {
            sha: bool(git(repo, "grep", "-l", sha, head, "--", "quant-lab/tests"))
            for sha in (
                "745b3797bfc3f69a1df4e8bc7171436c98996490",
                "88373c01cbfc41ac8edda5fe082d9e9d3db5f234",
                "1f7a0fa6ab55b022ce3a9900717b6d3c657cc477",
                "8fc2ba00f849670e4975c843ffba815fe55e53f6",
                "82e44cf0ed8b8edca42eb4427db4cd6d659dd79a",
            )
        },
        "acceptance": (
            "observed, not accepted: this commit is no longer the published candidate"
            if head != published
            else "observed"
        ),
    }


def main() -> None:
    print(json.dumps({"probe": "governance"}))
