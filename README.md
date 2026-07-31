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

Depending on the study, MPI may mean myocardial perfusion imaging, magnetic particle imaging, or
another project-specific protocol. State the expansion explicitly in every manuscript and record
the acquisition and reconstruction details needed to interpret voxel intensity.

## Contents

- [Analysis pipeline](#analysis-pipeline)
- [Features and output names](#features-and-output-names)
- [Input data requirements](#input-data-requirements)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Outputs and failure behavior](#outputs-and-failure-behavior)
- [Discretization](#choosing-discretization)
- [Mathematical reference](#mathematical-reference)
- [Reproducibility and quality control](#reproducible-mpi-workflow)
- [Methods reporting template](#methods-reporting-template)
- [Troubleshooting](#troubleshooting)

## Analysis pipeline

For every complete image/mask pair, the program performs the following sequence:

1. Discover files from the configured image and mask suffixes.
2. Load the volume and label map through SimpleITK/PyRadiomics.
3. Verify the requested label and compare image/mask physical geometry.
4. Apply the selected PyRadiomics parameters, including optional correction or resampling.
5. Discretize ROI intensities for histogram and texture calculations.
6. Calculate original-image intensity, shape, and texture features.
7. Export one row per case and record failures without discarding successful cases.

Only voxels belonging to the selected ROI label contribute to segment-based features. Shape is
calculated from the mask; other default feature families use voxel intensities inside that mask.

## Features and output names

The default run uses the original image, mask label 1, 3D calculation, 64 gray-level bins, and all
standard PyRadiomics feature families:

| Feature family | What it measures | Example output column |
| --- | --- | --- |
| First order | Intensity distribution without spatial relationships | `original_firstorder_Mean` |
| Shape | Physical size, compactness, and 3D geometry of the ROI | `original_shape_MeshVolume` |
| GLCM | Pairwise spatial relationships between neighboring gray levels | `original_glcm_Contrast` |
| GLRLM | Lengths of consecutive equal-gray-level runs | `original_glrlm_ShortRunEmphasis` |
| GLSZM | Sizes of connected equal-gray-level zones | `original_glszm_ZonePercentage` |
| GLDM | Sizes of local gray-level dependence neighborhoods | `original_gldm_DependenceEntropy` |
| NGTDM | Difference between a voxel gray level and its neighborhood | `original_ngtdm_Coarseness` |

The default matches the supplied legacy script. A custom PyRadiomics YAML file can fully control
image types, preprocessing, discretization, and enabled features. Mathematical definitions and
representative formulas are in [docs/RADIOMICS_FORMULAS.md](docs/RADIOMICS_FORMULAS.md).

Deprecated PyRadiomics features are not enabled. The exact column count can vary with dimensionality,
ROI validity, settings, and upstream version. The repository's synthetic 3D validation case produces
107 non-diagnostic feature columns.

## Input data requirements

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

Each case should satisfy these requirements:

- The image is a reconstructed scalar volume readable by SimpleITK.
- The mask is a scalar label map or compatible segmentation volume.
- Image and mask describe the same patient, scan, anatomy, and physical coordinate system.
- Voxel spacing, origin, direction matrix, and dimensionality are present and scientifically valid.
- The configured label exists and contains a three-dimensional ROI for default 3D shape analysis.
- Intensities have a documented physical or reconstructed meaning across all included cases.

The default names are `<ID>.nrrd` and `<ID>.seg.nrrd`. Other conventions can be selected with
`--image-suffix` and `--mask-suffix`. A custom YAML parameter file is recommended for vector
segmentations, resampling, filtered images, or study-specific preprocessing.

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

For a fixed number of bins $N_b$, PyRadiomics uses

$$
X_{b,k}=\begin{cases}
\left\lfloor N_b\dfrac{X_{gl,k}-\min(X_{gl})}
{\max(X_{gl})-\min(X_{gl})}\right\rfloor+1,
& X_{gl,k}<\max(X_{gl}),\\
N_b, & X_{gl,k}=\max(X_{gl}).
\end{cases}
$$

Changing discretization changes the histogram and every texture matrix. It can therefore change
feature values substantially even when the underlying image and mask are unchanged.

## Mathematical reference

The following formulas summarize the main quantities produced by the default configuration. They
are representative rather than exhaustive; the exact PyRadiomics definitions remain authoritative.

### Notation

Let the ROI contain $N_p$ voxel intensities

$$X=\{x_1,x_2,\ldots,x_{N_p}\}.$$

Let $P(i)$ be the number of ROI voxels assigned to discretized gray level $i$, and let

$$p(i)=\frac{P(i)}{N_p}, \qquad \sum_{i=1}^{N_g}p(i)=1,$$

where $N_g$ is the number of populated gray levels. Texture matrices use discretized values;
shape features do not depend on gray-level discretization.

### First-order intensity statistics

First-order features describe the ROI intensity distribution without considering voxel location.
The mean and population variance are

$$\mu=\frac{1}{N_p}\sum_{k=1}^{N_p}x_k,$$

$$\sigma^2=\frac{1}{N_p}\sum_{k=1}^{N_p}(x_k-\mu)^2.$$

Skewness and kurtosis describe distribution asymmetry and tail weight:

$$\operatorname{Skewness}=
\frac{\frac{1}{N_p}\sum_k(x_k-\mu)^3}{\sigma^3},$$

$$\operatorname{Kurtosis}=
\frac{\frac{1}{N_p}\sum_k(x_k-\mu)^4}{\sigma^4}.$$

PyRadiomics reports ordinary kurtosis rather than excess kurtosis. Histogram uniformity and entropy
are

$$\operatorname{Uniformity}=\sum_{i=1}^{N_g}p(i)^2,$$

$$\operatorname{Entropy}=-\sum_{i=1}^{N_g}p(i)\log_2\!\left(p(i)+\epsilon\right),$$

where $\epsilon$ prevents numerical evaluation of $\log(0)$. Greater entropy generally reflects a
more heterogeneous discretized intensity distribution, but interpretation remains protocol-specific.

### Three-dimensional shape

Let $V$ be mesh-derived ROI volume and $A$ its surface area. Surface-to-volume ratio and sphericity
are

$$\operatorname{SurfaceVolumeRatio}=\frac{A}{V},$$

$$\operatorname{Sphericity}=\frac{(36\pi V^2)^{1/3}}{A}.$$

Sphericity equals 1 for a perfect sphere and decreases as shape departs from a sphere. Because $V$
and $A$ are physical measurements, incorrect spacing or orientation metadata invalidates their
interpretation.

### Gray-level co-occurrence matrix (GLCM)

For displacement $\delta$, $p(i,j\mid\delta)$ is the normalized probability that gray levels $i$
and $j$ occur as a neighboring pair. Representative GLCM features include

$$\operatorname{Contrast}=\sum_i\sum_j(i-j)^2p(i,j),$$

$$\operatorname{JointEnergy}=\sum_i\sum_jp(i,j)^2,$$

$$\operatorname{IDM}=\sum_i\sum_j\frac{p(i,j)}{1+(i-j)^2}.$$

Contrast emphasizes large neighboring gray-level differences, whereas inverse difference moment
(IDM) is larger when neighboring gray levels are similar.

### Gray-level run-length matrix (GLRLM)

$P(i,j\mid\theta)$ counts runs of discretized gray level $i$ and length $j$ along direction
$\theta$. With $N_r=\sum_i\sum_jP(i,j)$,

$$\operatorname{ShortRunEmphasis}=\frac{1}{N_r}
\sum_i\sum_j\frac{P(i,j)}{j^2},$$

$$\operatorname{LongRunEmphasis}=\frac{1}{N_r}
\sum_i\sum_j j^2P(i,j).$$

Short-run emphasis increases with fine runs; long-run emphasis increases with extended homogeneous
runs. PyRadiomics evaluates the configured three-dimensional directions and combines the results.

### Gray-level size-zone matrix (GLSZM)

$P(i,j)$ counts connected zones of gray level $i$ and size $j$. A zone is direction-independent.
With $N_z=\sum_i\sum_jP(i,j)$,

$$\operatorname{SmallAreaEmphasis}=\frac{1}{N_z}
\sum_i\sum_j\frac{P(i,j)}{j^2},$$

$$\operatorname{LargeAreaEmphasis}=\frac{1}{N_z}
\sum_i\sum_j j^2P(i,j),$$

$$\operatorname{ZonePercentage}=\frac{N_z}{N_p}.$$

### Gray-level dependence matrix (GLDM)

$P(i,j)$ counts voxels of gray level $i$ with dependence size $j$. Neighboring voxels are dependent
when their gray-level difference is within threshold $\alpha$. With
$N_z=\sum_i\sum_jP(i,j)$,

$$\operatorname{SmallDependenceEmphasis}=\frac{1}{N_z}
\sum_i\sum_j\frac{P(i,j)}{j^2},$$

$$\operatorname{DependenceNonUniformity}=\frac{1}{N_z}
\sum_j\left(\sum_iP(i,j)\right)^2.$$

### Neighboring gray-tone difference matrix (NGTDM)

For gray level $i$, let $p_i$ be its probability and $s_i$ the sum of absolute differences between
voxels of that level and their local neighborhood averages. Coarseness is

$$\operatorname{Coarseness}=\frac{1}{\sum_i p_i s_i+\epsilon}.$$

Larger coarseness indicates slower local intensity variation under the selected discretization and
neighborhood definition. NGTDM contrast and busyness are detailed in
[docs/RADIOMICS_FORMULAS.md](docs/RADIOMICS_FORMULAS.md).

### Directional aggregation and units

GLCM and GLRLM features depend on spatial direction before aggregation. PyRadiomics builds the
configured directional matrices and returns aggregated segment-level values. First-order feature
units follow the input intensity scale; shape units follow the NRRD physical spacing; most normalized
texture features are dimensionless. Never compare feature values across studies solely by column
name—preprocessing, discretization, distance, dimensionality, and software settings must also match.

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

### Recommended quality-control checks

- Visually overlay each mask on its corresponding reconstructed image.
- Confirm ROI label, voxel count, connected components, and physical volume are plausible.
- Review every row in the `Failures` sheet and every message in the progress log.
- Plot intensity ranges and selected features to detect scale or reconstruction outliers.
- Assess feature stability under repeat segmentation and repeat acquisition when available.
- Remove unstable or highly redundant features within training data only.
- Perform normalization, harmonization, feature selection, and model fitting inside cross-validation
  folds to prevent information leakage.

## Methods reporting template

The following text can be adapted for a manuscript. Replace bracketed items and do not report a
setting that was changed through a custom YAML file:

> Radiomics features were extracted from reconstructed [expand MPI modality] volumes and
> corresponding ROI masks using `mpi-radiomics` v1.0.0 and the PyRadiomics v3.1.0 source at commit
> `6a761c4eb01905cfcb1139b0b158547c55edd4df`. Original three-dimensional images were analyzed using
> mask label 1. Intensities were discretized using a fixed bin count of 64. First-order, 3D shape,
> GLCM, GLRLM, GLSZM, GLDM, and NGTDM features were calculated. No image resampling or intensity
> normalization was requested by the default configuration; mask correction was enabled with a
> geometry tolerance of 0.001. Acquisition, reconstruction, segmentation, and downstream analysis
> procedures were [describe here].

At minimum, also report:

- scanner/system, tracer or signal source, acquisition protocol, and reconstruction algorithm;
- corrections, calibration, intensity units, voxel spacing, and any smoothing or denoising;
- segmentation method, readers, blinding, ROI label, and reproducibility assessment;
- resampling, interpolation, normalization, resegmentation, discretization, filters, and distances;
- software commit/version, parameter file, excluded cases, missing-data handling, and QC criteria;
- feature reduction, harmonization, model validation, and leakage-prevention strategy.

## Troubleshooting

| Problem | Likely cause | Recommended action |
| --- | --- | --- |
| `No complete image/mask pairs found` | Naming or suffix mismatch | Check the directory and use `--image-suffix`/`--mask-suffix` if needed |
| `Label (...) not present in mask` | Wrong ROI label | Inspect mask values and pass the correct `--label` |
| Image/mask geometry mismatch | Origin, spacing, direction, or size differs | Verify registration and metadata; do not rely blindly on mask correction |
| ROI has too few dimensions | Empty, single-voxel, line, or planar ROI | Correct the segmentation or use a custom YAML with scientifically justified 2D/`shape2D` settings |
| Some cases succeed and others fail | Case-specific data/geometry problem | Review the `Failures` sheet and log; use `--allow-partial` only intentionally |
| Extraction uses excessive memory | Too many parallel workers or a large ROI/matrix | Reduce `--workers`, increase bin width, or review preprocessing |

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

For standardized terminology and reporting, also cite:

> Zwanenburg A, et al. The Image Biomarker Standardization Initiative: Standardized Quantitative
> Radiomics for High-Throughput Image-based Phenotyping. *Radiology*. 2020;295(2):328-338.
> doi:10.1148/radiol.2020191145.

## License

MIT. See [LICENSE](LICENSE).
