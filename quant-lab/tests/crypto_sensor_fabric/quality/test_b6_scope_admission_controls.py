"""SENSOR-B6-GOVERNANCE-CLOSURE-R1 -- admission controls for the Bloc 6 grant.

The five Bloc 5 scope audits and the two evidence producers now admit the Bloc 6
quality plane through ONE manifest (``crypto_sensor_fabric.quality.scope``).
That creates two new ways for governance to rot, and this module closes both:

1. the manifest could admit a file Bloc 6 never added -- which would silently
   widen every one of the amended audits at once;
2. the amended audits could drift back to a hand-written list, so the manifest
   would stop being the thing that decides.

The `test_manifest_*` tests derive the added-path set from Git independently of
the manifest and require exact equality.  The `test_each_surface_*` tests prove
each amended surface consumes the manifest instead of restating it.  The
`test_grant_*` tests are the executed counterexamples: authorized Bloc 6 files
pass, while a new module, a suffix variant, a new configuration file and a
modified historical file are still refused.

Every fixture here is synthetic and offline: the only external program invoked
is ``git``, against this repository, with no network and no clock.

OFFLINE.  No network, no wall clock, no provider call.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from crypto_sensor_fabric.quality.scope import (
    B6_AUTHORIZED_PATHS,
    B6_AUTHORIZED_REPO_PATHS,
    B6_AUTHORIZED_ROOTS,
    B6_CONFIG_PATHS,
    admits,
    admits_repo,
    within_authorized_roots,
)

_HERE = Path(__file__).resolve()
_QUANT_LAB = _HERE.parents[3]
_REPO_ROOT = _HERE.parents[4]

#: The canonical publication this branch was cut from: the last commit that
#: contains no Bloc 6 file.
B6_BRANCH_BASE = "15dbd38a00020ccfa0423bfe515650b42d350860"

#: The seven Bloc 5 governance surfaces this checkpoint reconciles.
AMENDED_SURFACES = (
    "tests/crypto_sensor_fabric/normalization/test_b5_i05_scope_audit.py",
    "tests/crypto_sensor_fabric/normalization/"
    "test_b5_i05_i06_replay_safety/test_b5_i06_replay_safety.py",
    "tests/crypto_sensor_fabric/normalization/test_b5_i09_scope_audit.py",
    "tests/crypto_sensor_fabric/normalization/test_b5_i09_semantics.py",
    "tests/crypto_sensor_fabric/normalization/test_b5_i10_scope_audit.py",
    "tests/crypto_sensor_fabric/normalization/test_b5_i11_scope_audit.py",
)

#: The seventh surface needs no admission wording: its repair is the mechanical
#: republish of its own artifact (``python_files_scanned`` re-measured against
#: the tracked tree), so it is checked by re-deriving that count below.
I11R2_SURFACE = "tests/crypto_sensor_fabric/storage/test_i11r2_binding_audit.py"
I11R2_ARTIFACT = (
    "research/crypto_foundry/sensor_fabric/evidence/bloc_04/"
    "BLOC_04_I11R2_GOVERNANCE_BINDING_AUDIT.json"
)

#: The two evidence producers whose scope rows now admit the same grant.
AMENDED_PRODUCERS = (
    "research/crypto_foundry/sensor_fabric/scripts/b5_i06_replay_safety.py",
    "research/crypto_foundry/sensor_fabric/scripts/b5_i09_semantics.py",
)


def _git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=_REPO_ROOT,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return result.stdout


def _added_since_base() -> set[str]:
    """Every path under the four roots that exists now and did not at the base.

    Committed additions come from ``git diff --diff-filter=A``; an uncommitted
    addition (the control file itself, before its own commit) comes from
    ``git ls-files --others``.  Both are needed so the check is true both before
    and after the checkpoint is committed.
    """
    roots = [f"quant-lab/{root}" for root in B6_AUTHORIZED_ROOTS]
    committed = {
        line.removeprefix("quant-lab/")
        for line in _git(
            "diff",
            "--name-only",
            "--diff-filter=A",
            B6_BRANCH_BASE,
            "--",
            *roots,
        ).splitlines()
        if line.strip()
    }
    untracked = {
        line.removeprefix("quant-lab/")
        for line in _git("ls-files", "--others", "--exclude-standard", "--", *roots).splitlines()
        if line.strip()
    }
    return committed | untracked


# ---------------------------------------------------------------------------
# The manifest is exactly reality -- no wider, no narrower
# ---------------------------------------------------------------------------


def test_manifest_equals_the_paths_bloc_6_actually_added() -> None:
    """The grant is measured, not asserted: add a file and this fails."""
    actual = _added_since_base()
    granted = set(B6_AUTHORIZED_PATHS)
    assert granted - actual == set(), (
        f"the manifest admits files Bloc 6 never added: {sorted(granted - actual)}"
    )
    assert actual - granted == set(), (
        f"Bloc 6 added files the manifest does not admit: {sorted(actual - granted)}"
    )


def test_manifest_is_exact_file_only_and_within_the_authorized_roots() -> None:
    """No directory prefixes, no globs, no path escaping the four roots."""
    assert B6_AUTHORIZED_PATHS, "an empty grant would admit nothing at all"
    for path in B6_AUTHORIZED_PATHS:
        assert not path.endswith("/"), f"a directory prefix was admitted: {path}"
        assert "*" not in path, f"a glob was admitted: {path}"
        assert within_authorized_roots(path), f"outside the authorized roots: {path}"


def test_manifest_carries_the_seven_configuration_files() -> None:
    """The configuration grant is a closed set of seven, not the whole tree."""
    assert len(B6_CONFIG_PATHS) == 7, sorted(B6_CONFIG_PATHS)
    for path in B6_CONFIG_PATHS:
        assert path.startswith("config/crypto_sensor_fabric/"), path
        assert path.endswith(".yaml"), path


def test_repo_relative_grant_mirrors_the_quant_lab_relative_one() -> None:
    assert B6_AUTHORIZED_REPO_PATHS == {
        "quant-lab/" + path for path in B6_AUTHORIZED_PATHS
    }


# ---------------------------------------------------------------------------
# Positive and negative admission controls
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("path", sorted(B6_AUTHORIZED_PATHS))
def test_grant_admits_each_authorized_bloc_6_file(path: str) -> None:
    """POSITIVE CONTROL: every file Bloc 6 added is admitted, one at a time."""
    assert admits(path) is True, path
    assert admits_repo("quant-lab/" + path) is True, path


@pytest.mark.parametrize(
    "path",
    [
        # NEGATIVE: a module this grant never named, inside an admitted package
        "src/crypto_sensor_fabric/quality/unapproved.py",
        # NEGATIVE: a suffix variant of an admitted file
        "src/crypto_sensor_fabric/quality/quorum.py.bak",
        "src/crypto_sensor_fabric/quality/quorum.py.orig",
        # NEGATIVE: a new configuration file in an admitted directory
        "config/crypto_sensor_fabric/unapproved_policy.yaml",
        # NEGATIVE: a test file this grant never named
        "tests/crypto_sensor_fabric/quality/test_unapproved.py",
        # NEGATIVE: a new evidence artifact
        "research/crypto_foundry/sensor_fabric/evidence/bloc_06/unapproved.csv",
        # NEGATIVE: a modified historical production file
        "src/crypto_sensor_fabric/normalization/time/models.py",
        # NEGATIVE: a modified historical governance test
        "tests/crypto_sensor_fabric/normalization/test_b5_i05_scope_audit.py",
        # NEGATIVE: a Bloc 6 directory named as a prefix instead of as files
        "src/crypto_sensor_fabric/quality/",
        # NEGATIVE: a repository-root path outside the grant
        "quant-lab/README.md",
    ],
)
def test_grant_refuses_everything_it_did_not_name(path: str) -> None:
    """NEGATIVE CONTROL: admission stays an equality test."""
    assert admits(path) is False, path
    assert admits_repo(path) is False, path


def test_territory_is_weaker_than_admission_and_never_used_to_admit() -> None:
    """``within_authorized_roots`` bounds the manifest; it must not admit."""
    inside_but_unnamed = "src/crypto_sensor_fabric/quality/unapproved.py"
    assert within_authorized_roots(inside_but_unnamed) is True
    assert admits(inside_but_unnamed) is False


# ---------------------------------------------------------------------------
# Every amended surface consumes the manifest instead of restating it
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("surface", AMENDED_SURFACES)
def test_each_amended_surface_reads_the_manifest(surface: str) -> None:
    text = (_QUANT_LAB / surface).read_text(encoding="utf-8")
    assert "crypto_sensor_fabric.quality.scope" in text, (
        f"{surface} does not read the Bloc 6 manifest"
    )
    assert "B6_AUTHORIZED" in text or "B6_CONFIG" in text, (
        f"{surface} imports nothing from the manifest"
    )


def test_the_republished_binding_audit_measures_the_tracked_tree() -> None:
    """The seventh surface: its artifact must state the committed .py count."""
    import json

    text = (_QUANT_LAB / I11R2_SURFACE).read_text(encoding="utf-8")
    assert "python_files_scanned" in text, I11R2_SURFACE
    payload = json.loads((_QUANT_LAB / I11R2_ARTIFACT).read_text(encoding="utf-8"))
    tracked = [
        line
        for line in _git("ls-files", "*.py").splitlines()
        if line.strip()
    ]
    assert payload["python_files_scanned"] == len(tracked), (
        "the binding audit was not republished against the tracked tree"
    )


@pytest.mark.parametrize("producer", AMENDED_PRODUCERS)
def test_each_amended_producer_reads_the_manifest(producer: str) -> None:
    text = (_QUANT_LAB / producer).read_text(encoding="utf-8")
    assert "crypto_sensor_fabric.quality.scope" in text, (
        f"{producer} does not read the Bloc 6 manifest"
    )


def test_no_amended_surface_restates_the_quality_module_list() -> None:
    """A hard-coded copy would defeat the single source of truth."""
    marker = 'src/crypto_sensor_fabric/quality/scoring.py",'
    for surface in AMENDED_SURFACES:
        text = (_QUANT_LAB / surface).read_text(encoding="utf-8")
        assert marker not in text, (
            f"{surface} restates the granted file list instead of importing it"
        )
