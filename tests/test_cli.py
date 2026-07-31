from pathlib import Path

import pytest

from mpi_radiomics.cli import _plain_value, build_parser, discover_cases, runtime_versions


def test_discovers_pairs_and_reports_missing_masks(tmp_path: Path) -> None:
    (tmp_path / "001.nrrd").touch()
    (tmp_path / "001.seg.nrrd").touch()
    (tmp_path / "patient-A.nrrd").touch()
    (tmp_path / "notes.txt").touch()

    cases, missing = discover_cases(tmp_path)

    assert [case.case_id for case in cases] == ["001"]
    assert missing[0]["ID"] == "patient-A"
    assert "Missing mask" in missing[0]["error"]


def test_parser_rejects_two_discretization_modes() -> None:
    parser = build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["--bin-count", "64", "--bin-width", "5"])


def test_plain_value_converts_scalar_like_object() -> None:
    class Scalar:
        def item(self) -> float:
            return 2.5

    assert _plain_value(Scalar()) == 2.5


def test_runtime_versions_include_pinned_source() -> None:
    versions = runtime_versions()
    assert versions["mpi_radiomics"] == "1.0.0"
    assert "6a761c4" in versions["pyradiomics_source"]
