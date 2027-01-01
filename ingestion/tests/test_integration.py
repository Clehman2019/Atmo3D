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
    assert len(result["pressure"]) == 5
    assert len(result["boundary"]) == 10

    print("Missing-value counts:", result)

def test_transform_real_rrfs():

    import numpy as np

    from ingestion.decode import decode_grib
    from ingestion import validate
    from ingestion import transform

    expected_time = os.getenv("ATMO3D_RRFS_INIT")
    forecast_hour = os.getenv("ATMO3D_RRFS_FHOUR")

    if expected_time is None and forecast_hour is None:
        pytest.skip("RRFS environment variables not set.")

    if expected_time is None or forecast_hour is None:
        pytest.fail("Both RRFS environment variables are required.")

    step = int(forecast_hour)

    data_dir = Path(__file__).resolve().parents[1]

    datasets = []

    try:

        pressure = decode_grib(
            data_dir / "rrfs_pressure.grib2"
        )
        datasets.extend(pressure)

        boundary = decode_grib(
            data_dir / "rrfs_boundary.grib2"
        )
        datasets.extend(boundary)

        validate.validate_forecast(
            pressure, boundary, expected_time, step
        )

        expected_bytes = 1059 * 1799 * 4

        # Test geographic grid.
        grid = transform.transform_grid(pressure[0])

        assert grid[:3] == (1, 1799, 1059)
        assert len(grid[3]) == 1059 * 1799 * 8
        assert len(grid[4]) == 1059 * 1799 * 8

        # Test pressure-level records.
        levels = []

        fields = validate.validate_variables(
            pressure, validate.PRESSURE_UNITS
        )

        for record in transform.transform_pressure(
            pressure, step
        ):

            assert record[0] == step
            assert len(record) == 7

            levels.append(record[1])

            for field in record[2:]:
                assert len(field) == expected_bytes

            # Verify that serialization preserves actual values.
            if record[1] == 850:

                restored = np.frombuffer(
                    record[2], dtype="<f4"
                ).reshape(1059, 1799)

                original = fields["t"].sel(
                    isobaricInhPa=850
                ).values

                np.testing.assert_array_equal(
                    restored, original
                )

        assert levels == list(range(1000, 99, -25))

        # Test boundary records.
        records = transform.transform_boundary(
            boundary, step
        )

        expected_columns = {
            "surface_data": 3,
            "data_2m": 2,
            "data_10m": 3,
            "tropopause_data": 6
        }

        assert set(records) == set(expected_columns)

        for table, record in records.items():

            assert record[0] == step
            assert len(record) == expected_columns[table]

            for field in record[1:]:
                assert len(field) == expected_bytes

        print("Successfully transformed 37 pressure records.")
        print("Successfully transformed 4 boundary records.")
        print("Successfully transformed geographic grid.")

    finally:

        for dataset in datasets:
            dataset.close()