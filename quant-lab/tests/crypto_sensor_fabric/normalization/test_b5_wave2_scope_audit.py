"""SENSOR-B5-WAVE2 - prospective exact-file scope audit.

A checkpoint that proves what it added has also to prove what it did not.  This
audit is the Wave 2 counterpart of the I01/I05/I08/I09/I10/I11 and Wave 1 scope
audits, and it records the EXACT-FILE admission this wave performs:

* ``duplicates/`` is exactly the four I17 modules, ``generation/`` exactly the
  three I18 modules, ``query/`` exactly the three I19 modules, and ``lineage/``
  exactly the two I16 modules -- each named individually, so a fourth module in
  any package is an unapproved surface;
* no I20, I22 or I23 surface exists (no quality package, no second-generation
  audit layer, no ``normalization/query.py`` or ``normalization/writer.py``
  module that would shadow the authorized packages);
* the new packages import no provider, open no socket, read no clock and write no
  file: the boundary is pure;
* the deferred authority contracts are not invented here -- no
  ``REPLAY_EVIDENCE_RECORD_BINDING_V1``, no
  ``OPERATOR_CUSTODY_SOURCE_AUTHORITY_RECORD_V1``, no ``B5_I08_UNITS_V1``
  admission;
* ``LINEAGE_GATE`` is not closed and ``REPLAY_RECORD_BINDING_ESTABLISHED`` is not
  flipped: a Wave 2 implementation checkpoint earns no gate;
* the ratified 24-symbol root API is unchanged and the new surfaces are reachable
  only by their explicit paths.

OFFLINE.  No network, no wall clock, no filesystem writes.
"""

from __future__ import annotations

import ast
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_QUANT_LAB = _HERE.parents[2]
_SRC = _QUANT_LAB / "src"
_PACKAGE = _SRC / "crypto_sensor_fabric" / "normalization"


#: The exact-file admission of SENSOR-B5-WAVE2-LINEAGE-GENERATION-QUERY-R1.
#: Historical entries are preserved verbatim; the Wave 2 modules are named one by
#: one.  A module absent from this map is an unapproved surface.
FROZEN_MODULES = {
    "lineage": ["__init__.py", "evidence.py"],
    "duplicates": ["__init__.py", "engine.py", "enums.py", "models.py"],
    "generation": ["__init__.py", "models.py", "writer.py"],
    # DISCLOSED WAVE 3 (SENSOR-B5-WAVE3-INTEGRATION-AND-WAVE2-CLOSURE-R2): the
    # I22 offline replay lands inside the already-admitted ``query`` package, so
    # the exact-file closure names it.  A module absent from this map is still
    # an unapproved surface.
    "query": ["__init__.py", "boundary.py", "golden_replay.py", "models.py"],
}

#: Directories and bare modules that belong to LATER checkpoints (I20, I22, I23)
#: or to the deferred authority contracts, and must not exist.
FORBIDDEN_LATER_PATHS = (
    "quality",
    "replay_binding",
    "custody_source",
    "golden",
    "query.py",
    "writer.py",
    "duplicates.py",
    "query_v2",
)

#: The checkpoint suites this wave authored, one per frozen checkpoint plus the
#: extended end-to-end controls.
CHECKPOINT_SUITES = (
    "test_b5_i16_lineage_resolution.py",
    "test_b5_i17_duplicates_revisions.py",
    "test_b5_i18_generation_publication.py",
    "test_b5_i19_canonical_query.py",
    "test_b5_i21_wave1_controls.py",
)

#: Deferred authority contract identifiers.  Their ABSENCE as DECLARED NAMES is
#: the evidence that this wave did not invent the approval it does not have;
#: naming them in prose is the disclosure, not the implementation.
DEFERRED_CONTRACT_TOKENS = (
    "REPLAY_EVIDENCE_RECORD_BINDING_V1",
    "OPERATOR_CUSTODY_SOURCE_AUTHORITY_RECORD_V1",
    "B5_I08_UNITS_V1",
)

#: The three PURE Wave 2 packages: text in, verdict out.  ``generation`` is the
#: writer and therefore legitimately touches the filesystem (it reuses the Bloc 4
#: blob store and atomic publish), so it is audited separately below.
PURE_PACKAGES = ("duplicates", "lineage", "query")


def _modules(*packages: str) -> list[Path]:
    paths: list[Path] = []
    for package in packages:
        paths.extend(sorted((_PACKAGE / package).glob("*.py")))
    return paths


def _wave2_sources() -> dict[str, str]:
    return {
        path.relative_to(_PACKAGE).as_posix(): path.read_text(encoding="utf-8")
        for path in _modules("duplicates", "generation", "query", "lineage")
    }


def _imported_modules(*packages: str) -> set[str]:
    found: set[str] = set()
    for name, text in _wave2_sources().items():
        if packages and name.split("/", 1)[0] not in packages:
            continue
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Import):
                found.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                found.add("." * node.level + (node.module or ""))
    return found


def _declared_names() -> set[str]:
    """Every identifier the Wave 2 source DECLARES or references as a name.

    A disclosure that NAMES a deferred contract in prose is evidence for the
    deferral; a contract that appears as a declared constant, class or attribute
    is an implementation.  Only the latter is a finding, so the audit reads the
    AST rather than the raw text -- the same reasoning the I01 audit records for
    its prefix-collision check.
    """
    names: set[str] = set()
    for text in _wave2_sources().values():
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names.add(node.name)
            elif isinstance(node, ast.Name):
                names.add(node.id)
            elif isinstance(node, ast.Attribute):
                names.add(node.attr)
            elif isinstance(node, ast.keyword) and node.arg:
                names.add(node.arg)
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names.add(node.target.id)
    return names


# ---------------------------------------------------------------------------
# Exact-file admission
# ---------------------------------------------------------------------------


def test_every_wave2_package_holds_exactly_its_admitted_modules() -> None:
    for package, expected in FROZEN_MODULES.items():
        files = sorted(entry.name for entry in (_PACKAGE / package).iterdir() if entry.suffix == ".py")
        assert files == expected, package


def test_no_later_checkpoint_surface_exists() -> None:
    present = {entry.name for entry in _PACKAGE.iterdir()}
    for forbidden in FORBIDDEN_LATER_PATHS:
        assert forbidden not in present, f"later-checkpoint surface leaked: {forbidden}"


def test_the_fixture_corpus_of_another_checkpoint_is_not_authored_here() -> None:
    """I20 fixtures belong to the independent verification stream.

    A Wave 2 implementation checkpoint that shipped its own I20 corpus would be
    verifying itself, so the absence is a control, not an oversight.
    """
    fixtures = _QUANT_LAB / "tests" / "crypto_sensor_fabric" / "fixtures"
    present = {entry.name for entry in fixtures.iterdir()}
    for forbidden in ("i20", "i22", "i23"):
        assert forbidden not in present, forbidden


def test_every_checkpoint_suite_exists() -> None:
    for name in CHECKPOINT_SUITES:
        assert (_HERE / name).is_file(), name


def _admitted(relative: str) -> bool:
    package, _, name = relative.partition("/")
    return name in FROZEN_MODULES.get(package, ())


def test_admission_is_exact_file_only() -> None:
    for admitted in (
        "lineage/evidence.py",
        "duplicates/engine.py",
        "generation/writer.py",
        "query/boundary.py",
    ):
        assert _admitted(admitted), admitted
    for refused in (
        "duplicates/extra.py",
        "duplicates/engine.py.bak",
        "generation/writer2.py",
        "query/boundary_v2.py",
        "lineage/resolution.py",
        "quality/gates.py",
    ):
        assert not _admitted(refused), refused


# ---------------------------------------------------------------------------
# Purity of the new packages
# ---------------------------------------------------------------------------


def test_no_network_or_provider_import_anywhere_in_wave2() -> None:
    imported = _imported_modules()
    for forbidden in (
        "requests",
        "httpx",
        "aiohttp",
        "socket",
        "urllib.request",
        "urllib3",
        "websockets",
        "crypto_sensor_fabric.providers",
        "crypto_sensor_fabric.probes.runner",
        "crypto_sensor_fabric.storage.paths",
    ):
        assert forbidden not in imported, forbidden


def test_the_pure_packages_import_no_filesystem_backend() -> None:
    imported = _imported_modules(*PURE_PACKAGES)
    for forbidden in ("pathlib", "os", "shutil", "duckdb", "pyarrow", "pandas"):
        assert forbidden not in imported, forbidden


def test_the_pure_packages_have_no_clock_and_no_randomness() -> None:
    for name, text in _wave2_sources().items():
        if name.split("/", 1)[0] not in PURE_PACKAGES:
            continue
        for forbidden in (
            "datetime.now",
            "datetime.utcnow",
            "date.today",
            "time.time",
            "random.",
            "secrets.",
            "uuid",
        ):
            assert forbidden not in text, f"{name} references {forbidden}"


def test_the_writers_only_clock_and_entropy_are_injected_and_staging_local() -> None:
    """A generation's BYTES must not depend on the clock or on entropy.

    The writer legitimately needs both -- a build timestamp for the publication
    receipt and a unique staging filename for the atomic link -- so this audit
    pins where they may appear: the injectable default clock, and the staging
    directory only.  The generation RECORD excludes build time (the I18 tests
    prove byte-identical reproduction), so neither reaches a published identity.
    """
    writer = (_PACKAGE / "generation" / "writer.py").read_text(encoding="utf-8")
    assert "def _default_clock" in writer
    assert "self._clock" in writer
    assert "datetime.now" in writer.split("def _default_clock", 1)[1].split(
        "class T1GenerationWriter", 1
    )[0]
    assert "generation-staging" in writer
    for name, text in _wave2_sources().items():
        if name == "generation/writer.py":
            continue
        for forbidden in ("datetime.now", "uuid", "time.time"):
            assert forbidden not in text, f"{name} references {forbidden}"


def test_the_new_packages_declare_no_gate_and_no_approval() -> None:
    names = _declared_names()
    for forbidden in ("OPERATOR_ACCEPTED", "IMPLEMENTATION_PASS"):
        assert forbidden not in names, forbidden
    # ``APPROVED_PROVIDER_...`` is a LINEAGE GATE BLOCKER name (the evidence that
    # no approval exists), never an approval flag: it must not appear as a
    # value-True declaration anywhere in the wave.
    assert "APPROVED_PROVIDER_EVIDENCE_GRANTED" not in names


# ---------------------------------------------------------------------------
# Deferred contracts and gate dispositions
# ---------------------------------------------------------------------------


def test_no_deferred_contract_identifier_is_invented_in_the_source() -> None:
    names = _declared_names()
    for token in DEFERRED_CONTRACT_TOKENS:
        assert token not in names, f"{token} must stay deferred, not implemented"


def test_the_lineage_gate_is_not_closed_by_this_wave() -> None:
    from crypto_sensor_fabric.normalization.lineage import (
        LINEAGE_GATE_CLOSED,
        LINEAGE_GATE_STATE,
        lineage_gate_disposition,
    )

    assert LINEAGE_GATE_STATE == "NOT_CLOSED"
    assert LINEAGE_GATE_CLOSED is False
    from crypto_sensor_fabric.contracts.enums import SensorFamily as _Family

    disposition = lineage_gate_disposition(covered_families=tuple(_Family))
    assert disposition.closed is False
    assert "NO_APPROVED_PROVIDER_EVIDENCE" in {
        blocker.value for blocker in disposition.blockers
    }


def test_the_replay_binding_is_not_flipped_as_an_integration_shortcut() -> None:
    from crypto_sensor_fabric.normalization.consumer import policy

    assert policy.REPLAY_RECORD_BINDING_ESTABLISHED is False


def test_the_ratified_root_api_is_unchanged() -> None:
    import crypto_sensor_fabric.normalization as normalization

    assert len(normalization.__all__) == 24
    for absent in (
        "query_t1",
        "T1Query",
        "group_duplicates",
        "stage_generation",
        "resolve_lineage",
        "T1GenerationWriter",
    ):
        assert absent not in normalization.__all__, absent
        assert not hasattr(normalization, absent), absent


def test_each_wave2_package_is_reachable_only_by_its_explicit_path() -> None:
    from crypto_sensor_fabric.normalization import duplicates, generation, query
    from crypto_sensor_fabric.normalization import lineage as lineage_package

    for package in (duplicates, generation, query, lineage_package):
        assert package.__all__, package.__name__
        assert len(set(package.__all__)) == len(package.__all__), package.__name__
        for name in package.__all__:
            assert hasattr(package, name), f"{package.__name__}.{name}"
            assert not name.startswith("_"), f"{package.__name__}.{name}"
