# MPI Radiomics Feature Extraction

A reproducible command-line workflow for extracting radiomics features from reconstructed MPI
scan volumes and matching region-of-interest masks. It wraps
[PyRadiomics v3.1.0 source](https://pyradiomics.readthedocs.io/en/stable/) and exports analysis-ready Excel
or CSV tables.

> **Research use only.** This software is not a medical device and has not been validated for
> diagnosis, prognosis, treatment selection, or other clinical decisions. De-identify data and
> obtain the required ethics, privacy, and institutional approvals.

“MPI” can refer to different imaging workflows across fields. This code is modality-agnostic: it
requires a reconstructed scalar image and a spatially aligned label mask. The investigator remains
responsible for validating acquisition-, reconstruction-, tracer-, and modality-specific behavior.

## What it extracts

The default run uses the original image, mask label 1, 3D calculation, 64 gray-level bins, and all
standard PyRadiomics feature families:

- first-order intensity statistics;
- 3D shape;
- GLCM, GLRLM, GLSZM, GLDM, and NGTDM texture features.

The default matches the supplied legacy script. A custom PyRadiomics YAML file can fully control
image types, preprocessing, discretization, and enabled features. Mathematical definitions and
representative formulas are in [docs/RADIOMICS_FORMULAS.md](docs/RADIOMICS_FORMULAS.md).

## Input layout

Place paired NRRD files in one directory. The identifier may be numeric or text:

```text
Pooled_Data/
├── 001.nrrd
├── 001.seg.nrrd
├── patient-A.nrrd
└── patient-A.seg.nrrd
```

The image and mask must share a physical coordinate system. By default, label value 1 defines the
ROI. Patient data and common medical-image formats are excluded by `.gitignore`.

## Installation

Use Python 3.9–3.11; Python 3.10 is used in continuous integration. The project pins the immutable
upstream commit corresponding to PyRadiomics v3.1.0 because its PyPI archive contains inconsistent
version metadata that modern `pip` rejects.

```bash
git clone https://github.com/AmirGhaffari96/mpi-radiomics-feature-extraction.git
cd mpi-radiomics-feature-extraction
python3.10 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -e .
```

## Quick start

```bash
mpi-radiomics \
  --input-dir Pooled_Data \
  --output MPI_Radiomics_Features.xlsx \
  --workers 8
```

The backward-friendly script entry point is also available:

```bash
python extract_radiomics.py --input-dir Pooled_Data --output results.csv
```

Useful options:

```bash
# Use fixed bin width instead of the 64-bin default
mpi-radiomics --input-dir Pooled_Data --output results.xlsx --bin-width 5

# Use a complete PyRadiomics parameter file
mpi-radiomics --input-dir Pooled_Data --output results.xlsx --params config/example.yaml

# Extract a different mask label and tolerate partial cohort failures
mpi-radiomics --input-dir Pooled_Data --output results.xlsx --label 2 --allow-partial

# See all options
mpi-radiomics --help
```

## Outputs and failure behavior

For `results.xlsx`, the tool creates:

- `results.xlsx` with `Radiomics` and `Failures` sheets;
- `results.log` with per-case progress;
- `results.run.json` with paths, parameters, counts, worker number, and runtime.

For CSV output, failures are written to `results_failures.csv`. Missing masks and extraction errors
do not stop the remaining cases. The final exit status is nonzero if any case failed unless
`--allow-partial` is supplied, which makes this behavior visible in automated pipelines.

## Choosing discretization

The inherited default is `binCount: 64`. Fixed bin count normalizes each ROI's range into the same
number of bins but changes effective bin width between cases. A fixed `binWidth` retains a common
intensity step and is often preferable when intensities are quantitative and comparable. This is a
study-design decision: select one approach *before* analysis and do not mix them within a model.

PyRadiomics aligns fixed-width bins to zero and uses

$$X_{b,k}=\left\lfloor\frac{X_{gl,k}}{w}\right\rfloor-
\left\lfloor\frac{\min(X_{gl})}{w}\right\rfloor+1,$$

where $X_{gl,k}$ is a voxel intensity and $w$ is bin width. See the formula note for definitions
and links to the authoritative implementation.

## Reproducible MPI workflow

1. Reconstruct and quality-control scans using a locked protocol.
2. Export quantitative volumes with correct spacing, origin, direction, and units.
3. Create ROI masks in the same physical coordinate system.
4. Define resampling, normalization, discretization, and feature settings prospectively.
5. Run extraction and retain the parameter file, `.run.json`, software version, and logs.
6. Assess segmentation and test-retest stability, then control multiplicity and data leakage.
7. Validate models on an independent cohort before drawing clinical conclusions.

Geometry correction can reconcile very small header discrepancies; it is not a substitute for
checking registration. Shape features are meaningful only when physical voxel metadata are valid.

## Development

```bash
python -m pip install -e ".[dev]"
ruff check .
pytest -q
```

Contributions are described in [CONTRIBUTING.md](CONTRIBUTING.md). Please never open an issue or
commit containing protected health information.

## Citation and standards

If you use the extracted features in research, cite PyRadiomics and report its version and full
parameterization. The formula note links the PyRadiomics documentation and the Image Biomarker
Standardisation Initiative (IBSI). A suitable software citation is:

> van Griethuysen JJM, et al. Computational Radiomics System to Decode the Radiographic Phenotype.
> *Cancer Research*. 2017;77(21):e104-e107. doi:10.1158/0008-5472.CAN-17-0339.

## License

MIT. See [LICENSE](LICENSE).
