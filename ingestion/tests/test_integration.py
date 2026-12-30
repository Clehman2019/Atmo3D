"""Optional integration test using real RRFS GRIB2 files."""

import os
from pathlib import Path

import pytest

from ingestion.validate import validate_files


def test_decode_and_validate_real_rrfs():
    """Verify that real RRFS data can be decoded and validated."""

    expected_time = os.getenv("ATMO3D_RRFS_INIT")
    forecast_hour = os.getenv("ATMO3D_RRFS_FHOUR")

    # Skip integration testing during normal unit test runs.
    if expected_time is None and forecast_hour is None:

        pytest.skip(
            "Set ATMO3D_RRFS_INIT and ATMO3D_RRFS_FHOUR to run."
        )

    if expected_time is None or forecast_hour is None:

        pytest.fail(
            "Both RRFS forecast environment variables must be set."
        )

    # Locate the ingestion directory.
    data_dir = Path(__file__).resolve().parents[1]

    # Decode and validate both real GRIB2 files.
    result = validate_files(
        data_dir / "rrfs_pressure.grib2",
        data_dir / "rrfs_boundary.grib2",
        expected_time,
        int(forecast_hour)
    )

    # Verify the number of validated variables.
    assert len(result["pressure"]) == 6
    assert len(result["boundary"]) == 11

    print("Missing-value counts:", result)