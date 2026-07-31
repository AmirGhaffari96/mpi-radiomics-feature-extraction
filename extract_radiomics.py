#!/usr/bin/env python3
"""Backward-friendly entry point for the MPI radiomics command-line tool."""

from mpi_radiomics.cli import main

if __name__ == "__main__":
    raise SystemExit(main())

