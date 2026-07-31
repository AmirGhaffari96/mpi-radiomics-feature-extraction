# Radiomics definitions and representative formulas

This note makes the mathematical meaning of the extracted feature families explicit. It is a
study aid and methods-writing reference, not a replacement for the exact implementation in
[PyRadiomics v3.1.0](https://pyradiomics.readthedocs.io/en/stable/features.html) or the
[Image Biomarker Standardisation Initiative (IBSI)](https://ibsi.readthedocs.io/). PyRadiomics
definitions govern the generated values.

## Notation and discretization

Let the ROI contain voxel intensities

$$X = \{x_1,x_2,\ldots,x_{N_p}\},$$

where $N_p$ is the number of voxels inside mask label 1 by default. Texture features require
discretized gray levels. With this repository's legacy-compatible fixed bin count $N_g=64$,
intensities are assigned to 64 bins spanning the ROI range. For pre-discretization intensity
$X_{gl,k}$ and fixed bin width $w$, PyRadiomics uses bins aligned to zero:

$$X_{b,k}=\left\lfloor\frac{X_{gl,k}}{w}\right\rfloor-
\left\lfloor\frac{\min(X_{gl})}{w}\right\rfloor+1.$$

For fixed bin count $N_b$,

$$X_{b,k}=\begin{cases}
\left\lfloor N_b\dfrac{X_{gl,k}-\min(X_{gl})}{\max(X_{gl})-\min(X_{gl})}\right\rfloor+1,
&X_{gl,k}<\max(X_{gl}),\\
N_b,&X_{gl,k}=\max(X_{gl}).
\end{cases}$$

Bin count and bin width produce different texture matrices and must not be mixed within a study.
Record reconstruction, calibration,
resampling, normalization, discretization, and segmentation procedures before analysis.

Define the histogram count $P(i)$ and probability $p(i)$ for gray level $i$ as

$$p(i)=\frac{P(i)}{N_p}, \qquad \sum_{i=1}^{N_g}p(i)=1.$$

## First-order statistics

First-order features describe the intensity distribution without spatial information.

Mean:

$$\mu=\frac{1}{N_p}\sum_{k=1}^{N_p}x_k.$$

Variance and standard deviation:

$$\sigma^2=\frac{1}{N_p}\sum_{k=1}^{N_p}(x_k-\mu)^2, \qquad \sigma=\sqrt{\sigma^2}.$$

Skewness and kurtosis:

$$\operatorname{Skewness}=\frac{\frac{1}{N_p}\sum_k(x_k-\mu)^3}{\sigma^3},$$

$$\operatorname{Kurtosis}=\frac{\frac{1}{N_p}\sum_k(x_k-\mu)^4}{\sigma^4}.$$

PyRadiomics reports ordinary kurtosis (not excess kurtosis). Energy, uniformity, and entropy are

$$\operatorname{Energy}=\sum_{k=1}^{N_p}(x_k+c)^2,$$

$$\operatorname{Uniformity}=\sum_{i=1}^{N_g}p(i)^2,$$

$$\operatorname{Entropy}=-\sum_{i=1}^{N_g}p(i)\log_2\!\left(p(i)+\epsilon\right),$$

where $c$ is `voxelArrayShift` (zero in this repository unless supplied in a parameter file) and
$\epsilon$ avoids $\log(0)$ numerically.

## Three-dimensional shape

Shape is computed from the mask and is independent of image intensity. Let $V$ be mesh volume,
$A$ mesh surface area, and $a\ge b\ge c$ the principal-axis lengths derived from the ROI covariance
eigenvalues.

Surface-to-volume ratio and sphericity are

$$\operatorname{SVR}=\frac{A}{V},$$

$$\operatorname{Sphericity}=\frac{(36\pi V^2)^{1/3}}{A}.$$

Elongation and flatness are

$$\operatorname{Elongation}=\frac{b}{a}, \qquad
\operatorname{Flatness}=\frac{c}{a}.$$

Physical spacing and orientation metadata therefore matter; do not strip them from NRRD files.

## Gray-level co-occurrence matrix (GLCM)

For a displacement vector $\delta$, the GLCM counts neighboring voxel pairs with gray levels
$i$ and $j$. After normalization, $p(i,j\mid\delta)$ sums to one. PyRadiomics calculates matrices
over directions/distances and combines directional feature values according to its settings.

Contrast, joint energy, and inverse difference moment (IDM) are

$$\operatorname{Contrast}=\sum_{i=1}^{N_g}\sum_{j=1}^{N_g}(i-j)^2p(i,j),$$

$$\operatorname{JointEnergy}=\sum_i\sum_j p(i,j)^2,$$

$$\operatorname{IDM}=\sum_i\sum_j\frac{p(i,j)}{1+(i-j)^2}.$$

With marginal means $\mu_x,\mu_y$ and standard deviations $\sigma_x,\sigma_y$,

$$\operatorname{Correlation}=
\frac{\sum_i\sum_j p(i,j)(i-\mu_x)(j-\mu_y)}{\sigma_x\sigma_y}.$$

## Gray-level run-length matrix (GLRLM)

$P(i,j\mid\theta)$ counts collinear runs of gray level $i$ and length $j$ in direction $\theta$.
Let $N_r=\sum_i\sum_jP(i,j)$.

$$\operatorname{ShortRunEmphasis}=\frac{1}{N_r}\sum_i\sum_j\frac{P(i,j)}{j^2},$$

$$\operatorname{LongRunEmphasis}=\frac{1}{N_r}\sum_i\sum_j j^2P(i,j),$$

$$\operatorname{GrayLevelNonUniformity}=\frac{1}{N_r}\sum_i\left(\sum_jP(i,j)\right)^2.$$

## Gray-level size-zone matrix (GLSZM)

$P(i,j)$ counts connected zones of gray level $i$ and size $j$. A zone is a connected group of
voxels with the same discretized gray level; unlike a run, it is direction independent. Let
$N_z=\sum_i\sum_jP(i,j)$.

$$\operatorname{SmallAreaEmphasis}=\frac{1}{N_z}\sum_i\sum_j\frac{P(i,j)}{j^2},$$

$$\operatorname{LargeAreaEmphasis}=\frac{1}{N_z}\sum_i\sum_j j^2P(i,j),$$

$$\operatorname{ZonePercentage}=\frac{N_z}{N_p}.$$

## Gray-level dependence matrix (GLDM)

$P(i,j)$ counts voxels with gray level $i$ whose dependence size is $j$. Neighboring voxels are
dependent when their gray-level difference is within the configured threshold $\alpha$ (default
zero). Let $N_z=\sum_i\sum_jP(i,j)$.

$$\operatorname{SmallDependenceEmphasis}=\frac{1}{N_z}\sum_i\sum_j\frac{P(i,j)}{j^2},$$

$$\operatorname{LargeDependenceEmphasis}=\frac{1}{N_z}\sum_i\sum_j j^2P(i,j),$$

$$\operatorname{DependenceNonUniformity}=\frac{1}{N_z}\sum_j\left(\sum_iP(i,j)\right)^2.$$

## Neighboring gray-tone difference matrix (NGTDM)

For gray level $i$, let $n_i$ be its voxel count, $p_i=n_i/N_{v,p}$ its probability among voxels
with a valid neighborhood, and $s_i$ the sum of absolute differences between those voxels and
their neighborhood averages.

Coarseness is

$$\operatorname{Coarseness}=\frac{1}{\sum_i p_i s_i+\epsilon}.$$

Contrast is

$$\operatorname{Contrast}=
\left[\frac{1}{N_{g,p}(N_{g,p}-1)}\sum_i\sum_jp_ip_j(i-j)^2\right]
\left[\frac{1}{N_{v,p}}\sum_i s_i\right],$$

where $N_{g,p}$ is the number of gray levels with $p_i>0$. Busyness is

$$\operatorname{Busyness}=
\frac{\sum_i p_i s_i}{\sum_i\sum_j\left|ip_i-jp_j\right|}, \qquad p_i,p_j\ne0.$$

## Reproducibility checklist for MPI studies

- Use reconstructed scalar image volumes and spatially aligned ROI masks.
- Preserve voxel spacing, origin, direction, units, and reconstruction metadata.
- Define what “MPI” means in the study protocol and document tracer, acquisition, reconstruction,
  corrections, calibration, and intensity units where applicable.
- Freeze one segmentation protocol and assess inter-/intra-reader robustness when masks are manual.
- Choose either fixed bin count or fixed bin width before cohort analysis.
- Resample only when scientifically justified; record interpolation and target spacing.
- Fit normalization or harmonization only on training data to avoid data leakage.
- Report software and parameter versions. Each run writes a `.run.json` manifest.
- Validate feature stability with phantoms, repeat scans, or test-retest data before clinical claims.

## Primary references

1. van Griethuysen JJM, et al. Computational Radiomics System to Decode the Radiographic
   Phenotype. *Cancer Research*. 2017;77(21):e104-e107.
   [doi:10.1158/0008-5472.CAN-17-0339](https://doi.org/10.1158/0008-5472.CAN-17-0339)
2. Zwanenburg A, et al. The Image Biomarker Standardization Initiative: Standardized
   Quantitative Radiomics for High-Throughput Image-based Phenotyping. *Radiology*.
   2020;295(2):328-338. [doi:10.1148/radiol.2020191145](https://doi.org/10.1148/radiol.2020191145)
3. [PyRadiomics feature documentation](https://pyradiomics.readthedocs.io/en/stable/features.html)
4. [PyRadiomics customization and settings](https://pyradiomics.readthedocs.io/en/stable/customization.html)
