"""Command-line batch extraction of PyRadiomics features from NRRD image/mask pairs."""

from __future__ import annotations

import argparse
import json
import logging
import multiprocessing as mp
import os
import sys
import time
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from mpi_radiomics import PYRADIOMICS_SOURCE, __version__

DEFAULT_FEATURE_CLASSES = (
    "firstorder",
    "shape",
    "glcm",
    "glrlm",
    "glszm",
    "gldm",
    "ngtdm",
)


@dataclass(frozen=True)
class Case:
    """One image and matching segmentation."""

    case_id: str
    image_path: str
    mask_path: str


@dataclass(frozen=True)
class ExtractionConfig:
    """Serializable extractor configuration shared with worker processes."""

    params: str | None
    bin_count: int | None
    bin_width: float | None
    label: int
    force_2d: bool
    geometry_tolerance: float
    feature_classes: tuple[str, ...]


_WORKER_EXTRACTOR: Any | None = None


def discover_cases(
    input_dir: Path,
    image_suffix: str = ".nrrd",
    mask_suffix: str = ".seg.nrrd",
) -> tuple[list[Case], list[dict[str, str]]]:
    """Return sorted image/mask pairs and records for images with missing masks."""

    if not input_dir.is_dir():
        raise FileNotFoundError(f"Input directory does not exist: {input_dir}")
    if not image_suffix or not mask_suffix:
        raise ValueError("Image and mask suffixes must not be empty")

    cases: list[Case] = []
    missing: list[dict[str, str]] = []
    for image_path in sorted(input_dir.iterdir(), key=lambda path: path.name):
        name = image_path.name
        if not image_path.is_file() or not name.endswith(image_suffix) or name.endswith(mask_suffix):
            continue
        case_id = name[: -len(image_suffix)]
        mask_path = input_dir / f"{case_id}{mask_suffix}"
        if not mask_path.is_file():
            missing.append(
                {
                    "ID": case_id,
                    "stage": "discovery",
                    "error": f"Missing mask: {mask_path}",
                }
            )
            continue
        cases.append(Case(case_id, str(image_path), str(mask_path)))
    return cases, missing


def build_extractor(config: ExtractionConfig) -> Any:
    """Build a configured PyRadiomics extractor (imported lazily for fast CLI help/tests)."""

    try:
        from radiomics import featureextractor
    except ImportError as exc:  # pragma: no cover - environment-dependent
        raise RuntimeError(
            "PyRadiomics is not installed. Run: python -m pip install -e ."
        ) from exc

    logging.getLogger("radiomics").setLevel(logging.ERROR)
    if config.params:
        return featureextractor.RadiomicsFeatureExtractor(config.params)

    settings: dict[str, Any] = {
        "label": config.label,
        "force2D": config.force_2d,
        "correctMask": True,
        "geometryTolerance": config.geometry_tolerance,
    }
    if config.bin_width is not None:
        settings["binWidth"] = config.bin_width
    else:
        settings["binCount"] = config.bin_count or 64

    extractor = featureextractor.RadiomicsFeatureExtractor(**settings)
    extractor.enableImageTypeByName("Original")
    extractor.disableAllFeatures()
    for feature_class in config.feature_classes:
        extractor.enableFeatureClassByName(feature_class)
    return extractor


def _init_worker(config: ExtractionConfig) -> None:
    global _WORKER_EXTRACTOR
    _WORKER_EXTRACTOR = build_extractor(config)


def _plain_value(value: Any) -> Any:
    """Convert NumPy scalar-like results to spreadsheet/JSON-friendly Python values."""

    if hasattr(value, "item"):
        try:
            return value.item()
        except (ValueError, AttributeError):
            pass
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def runtime_versions() -> dict[str, str]:
    """Return explicit software provenance, including the pinned upstream source."""

    try:
        import radiomics

        reported_version = str(getattr(radiomics, "__version__", "unknown"))
    except ImportError:
        reported_version = "not installed"
    return {
        "mpi_radiomics": __version__,
        "pyradiomics_reported": reported_version,
        "pyradiomics_source": PYRADIOMICS_SOURCE,
    }


def _extract_one(case: Case) -> tuple[str, dict[str, Any] | None, str | None, float]:
    started = time.perf_counter()
    try:
        if _WORKER_EXTRACTOR is None:
            raise RuntimeError("Worker extractor was not initialized")
        result = _WORKER_EXTRACTOR.execute(case.image_path, case.mask_path)
        row = {"ID": case.case_id}
        row.update(
            {
                key: _plain_value(value)
                for key, value in result.items()
                if not key.startswith("diagnostics")
            }
        )
        return case.case_id, row, None, time.perf_counter() - started
    except Exception as exc:  # noqa: BLE001 - keep the remaining cohort running
        return case.case_id, None, f"{type(exc).__name__}: {exc}", time.perf_counter() - started


def run_extraction(
    cases: Sequence[Case],
    config: ExtractionConfig,
    workers: int,
) -> Iterable[tuple[str, dict[str, Any] | None, str | None, float]]:
    """Extract sequentially or through a spawn-safe process pool."""

    if workers < 1:
        raise ValueError("workers must be at least 1")
    if workers == 1:
        _init_worker(config)
        for case in cases:
            yield _extract_one(case)
        return

    with mp.Pool(processes=workers, initializer=_init_worker, initargs=(config,)) as pool:
        yield from pool.imap_unordered(_extract_one, cases)


def write_results(
    rows: list[dict[str, Any]],
    failures: list[dict[str, str]],
    output_path: Path,
) -> None:
    """Write an XLSX workbook or CSV plus a companion failures CSV."""

    try:
        import pandas as pd
    except ImportError as exc:  # pragma: no cover - environment-dependent
        raise RuntimeError("pandas is not installed. Run: python -m pip install -e .") from exc

    output_path.parent.mkdir(parents=True, exist_ok=True)
    feature_df = pd.DataFrame(rows)
    if not feature_df.empty:
        feature_df = feature_df.sort_values("ID")
    failure_df = pd.DataFrame(failures, columns=["ID", "stage", "error"])

    suffix = output_path.suffix.lower()
    if suffix == ".xlsx":
        with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
            feature_df.to_excel(writer, sheet_name="Radiomics", index=False)
            failure_df.to_excel(writer, sheet_name="Failures", index=False)
    elif suffix == ".csv":
        feature_df.to_csv(output_path, index=False)
        failure_df.to_csv(output_path.with_name(f"{output_path.stem}_failures.csv"), index=False)
    else:
        raise ValueError("Output must end in .xlsx or .csv")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Extract PyRadiomics features from reconstructed MPI NRRD image/mask pairs."
    )
    parser.add_argument("--input-dir", type=Path, default=Path("Pooled_Data"))
    parser.add_argument("--output", type=Path, default=Path("MPI_Radiomics_Features.xlsx"))
    parser.add_argument("--workers", type=int, default=max(1, min(8, os.cpu_count() or 1)))
    parser.add_argument("--image-suffix", default=".nrrd")
    parser.add_argument("--mask-suffix", default=".seg.nrrd")
    parser.add_argument("--label", type=int, default=1)
    parser.add_argument("--geometry-tolerance", type=float, default=1e-3)
    parser.add_argument("--force-2d", action="store_true")
    parser.add_argument("--allow-partial", action="store_true")
    parser.add_argument(
        "--progress-log",
        type=Path,
        help="Default: <output stem>.log",
    )
    parser.add_argument(
        "--params",
        type=Path,
        help="PyRadiomics YAML parameter file; overrides feature and discretization options.",
    )
    parser.add_argument(
        "--feature-classes",
        default=",".join(DEFAULT_FEATURE_CLASSES),
        help="Comma-separated feature classes used when --params is absent.",
    )
    discretization = parser.add_mutually_exclusive_group()
    discretization.add_argument("--bin-count", type=int)
    discretization.add_argument("--bin-width", type=float)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.workers < 1:
        raise SystemExit("--workers must be at least 1")
    if args.bin_count is not None and args.bin_count < 2:
        raise SystemExit("--bin-count must be at least 2")
    if args.bin_width is not None and args.bin_width <= 0:
        raise SystemExit("--bin-width must be greater than 0")
    if args.params and not args.params.is_file():
        raise SystemExit(f"Parameter file does not exist: {args.params}")

    classes = tuple(item.strip() for item in args.feature_classes.split(",") if item.strip())
    config = ExtractionConfig(
        params=str(args.params.resolve()) if args.params else None,
        bin_count=args.bin_count if args.bin_count is not None else 64,
        bin_width=args.bin_width,
        label=args.label,
        force_2d=args.force_2d,
        geometry_tolerance=args.geometry_tolerance,
        feature_classes=classes,
    )
    cases, failures = discover_cases(args.input_dir, args.image_suffix, args.mask_suffix)
    if not cases:
        print(f"No complete image/mask pairs found in {args.input_dir}", file=sys.stderr)
        return 1

    log_path = args.progress_log or args.output.with_suffix(".log")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    started = time.perf_counter()
    with log_path.open("w", encoding="utf-8") as log:
        for index, (case_id, row, error, elapsed) in enumerate(
            run_extraction(cases, config, args.workers), start=1
        ):
            if row is not None:
                rows.append(row)
                message = f"[{index}/{len(cases)}] ID {case_id} OK ({elapsed:.1f}s)"
            else:
                failures.append({"ID": case_id, "stage": "extraction", "error": error or "Unknown error"})
                message = f"[{index}/{len(cases)}] ID {case_id} FAILED: {error}"
            print(message)
            log.write(message + "\n")
            log.flush()

    write_results(rows, failures, args.output)
    manifest = {
        "software": runtime_versions(),
        "input_directory": str(args.input_dir.resolve()),
        "output": str(args.output.resolve()),
        "configuration": asdict(config),
        "workers": args.workers,
        "complete_pairs": len(cases),
        "successful_cases": len(rows),
        "failed_or_missing_cases": len(failures),
        "elapsed_seconds": round(time.perf_counter() - started, 3),
    }
    manifest_path = args.output.with_suffix(".run.json")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(
        f"Done in {manifest['elapsed_seconds']:.1f}s: {len(rows)}/{len(cases)} complete pairs "
        f"saved to {args.output}"
    )
    if failures and not args.allow_partial:
        print("One or more cases failed; use --allow-partial to return exit code 0.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
