# Contributing

Contributions are welcome through GitHub issues and pull requests.

1. Fork the repository and create a focused branch.
2. Create a Python 3.10 or 3.11 virtual environment.
3. Install development dependencies with `python -m pip install -e ".[dev]"`.
4. Run `ruff check .` and `pytest -q`.
5. Do not commit patient data, identifiers, images, masks, or derived spreadsheets.

For scientific changes, describe the image preprocessing, segmentation assumptions,
discretization, PyRadiomics version, and validation dataset in the pull request.

