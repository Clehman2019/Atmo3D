"""Integration tests using a real PostgreSQL database."""

import os

import numpy as np
import xarray as xr
import pytest
import psycopg

from ingestion import load
from ingestion import transform


TABLES = (
    "grid",
    "pressure_data",
    "surface_data",
    "data_2m",
    "data_10m",
    "tropopause_data"
)


@pytest.fixture
def database():

    if os.getenv("ATMO3D_TEST_DB") != "1":
        pytest.skip("Database integration testing disabled.")

    with psycopg.connect(
        host="localhost",
        port=5432,
        dbname="atmo3d",
        user="atmo3d_user",
        autocommit=True
    ) as connection:

        # Create temporary copies of the existing schema.
        with connection.cursor() as cursor:

            for table in TABLES:

                cursor.execute(
                    f"""
                    CREATE TEMP TABLE {table}
                    (LIKE public.{table} INCLUDING ALL)
                    """
                )

        yield connection


@pytest.fixture
def sample_records():

    values = np.array(
        [
            [280.5, 281.25],
            [279.75, np.nan]
        ],
        dtype=np.float32
    )

    array = xr.DataArray(
        values,
        dims=("y", "x")
    )

    binary = transform.serialize_array(array)

    grid_dataset = xr.Dataset(
        coords={
            "latitude": (
                ("y", "x"),
                [[40.0, 40.0], [41.0, 41.0]]
            ),
            "longitude": (
                ("y", "x"),
                [[-77.0, -76.0], [-77.0, -76.0]]
            )
        }
    )

    grid = transform.transform_grid(grid_dataset)

    pressure = [
        (
            6, level,
            binary, binary, binary, binary, binary
        )
        for level in range(1000, 99, -25)
    ]

    boundary = {
        "surface_data": (6, binary, binary),
        "data_2m": (6, binary),
        "data_10m": (6, binary, binary),
        "tropopause_data": (
            6, binary, binary, binary, binary, binary
        )
    }

    return grid, pressure, boundary, values


def test_database_insertion(database, sample_records):

    grid, pressure, boundary, _ = sample_records

    load.load_records(
        database,
        grid,
        pressure,
        boundary
    )

    expected_counts = {
        "grid": 1,
        "pressure_data": 37,
        "surface_data": 1,
        "data_2m": 1,
        "data_10m": 1,
        "tropopause_data": 1
    }

    with database.cursor() as cursor:

        for table, expected in expected_counts.items():

            cursor.execute(
                f"SELECT COUNT(*) FROM {table}"
            )

            assert cursor.fetchone()[0] == expected


def test_binary_round_trip(database, sample_records):

    grid, pressure, boundary, original = sample_records

    load.load_records(
        database,
        grid,
        pressure,
        boundary
    )

    with database.cursor() as cursor:

        cursor.execute(
            """
            SELECT temperature
            FROM pressure_data
            WHERE step = %s AND pressure_hpa = %s
            """,
            (6, 850)
        )

        binary = cursor.fetchone()[0]

    restored = np.frombuffer(
        binary,
        dtype="<f4"
    ).reshape(original.shape)

    np.testing.assert_array_equal(
        restored,
        original
    )


def test_transaction_rollback(database, sample_records):

    grid, pressure, boundary, _ = sample_records

    # Introduce a duplicate primary key.
    invalid_pressure = [
        pressure[0],
        pressure[0]
    ]

    with pytest.raises(psycopg.errors.UniqueViolation):

        load.load_records(
            database,
            grid,
            invalid_pressure,
            boundary
        )

    # All inserted records should have been rolled back.
    with database.cursor() as cursor:

        for table in TABLES:

            cursor.execute(
                f"SELECT COUNT(*) FROM {table}"
            )

            assert cursor.fetchone()[0] == 0