"""Load transformed RRFS atmospheric data into PostgreSQL."""

import argparse
from pathlib import Path
from getpass import getpass

import psycopg

from ingestion.decode import decode_grib
from ingestion import validate
from ingestion import transform


GRID_INSERT = """
    INSERT INTO grid
    (grid_id, nx, ny, latitude, longitude)
    VALUES (%s, %s, %s, %s, %s)
    ON CONFLICT (grid_id) DO NOTHING
"""


PRESSURE_INSERT = """
    INSERT INTO pressure_data
    (step, pressure_hpa, temperature, height, u, v, wz)
    VALUES (%s, %s, %s, %s, %s, %s, %s)
"""


BOUNDARY_INSERTS = {

    "surface_data": """
        INSERT INTO surface_data
        (step, surface_pressure, terrain_height)
        VALUES (%s, %s, %s)
    """,

    "data_2m": """
        INSERT INTO data_2m
        (step, temperature)
        VALUES (%s, %s)
    """,

    "data_10m": """
        INSERT INTO data_10m
        (step, u, v)
        VALUES (%s, %s, %s)
    """,

    "tropopause_data": """
        INSERT INTO tropopause_data
        (step, pressure, height, temperature, u, v)
        VALUES (%s, %s, %s, %s, %s, %s)
    """
}


def load_grid(cursor, record):
    """Insert the geographic grid if it does not exist."""

    cursor.execute(GRID_INSERT, record)

    # If the grid already exists, verify that it matches.
    if cursor.rowcount == 0:

        cursor.execute(
            """
            SELECT grid_id, nx, ny, latitude, longitude
            FROM grid
            WHERE grid_id = %s
            """,
            (record[0],)
        )

        existing = cursor.fetchone()

        if existing != record:
            raise ValueError(
                "Existing geographic grid does not match."
            )


def load_pressure(cursor, records):
    """Insert pressure-level records individually."""

    for record in records:
        cursor.execute(PRESSURE_INSERT, record)


def load_boundary(cursor, records):
    """Insert records into the four boundary tables."""

    for table, query in BOUNDARY_INSERTS.items():
        cursor.execute(query, records[table])


def load_records(
    connection,
    grid_record,
    pressure_records,
    boundary_records
):
    """Load one forecast hour within a database transaction."""

    with connection.transaction():

        with connection.cursor() as cursor:

            load_grid(cursor, grid_record)

            load_pressure(cursor, pressure_records)

            load_boundary(cursor, boundary_records)


def load_files(
    connection,
    pressure_path,
    boundary_path,
    expected_time,
    forecast_hour
):
    """Decode, validate, transform and load one forecast hour."""

    datasets = []

    try:

        # Decode GRIB2 files.
        pressure = decode_grib(pressure_path)
        datasets.extend(pressure)

        boundary = decode_grib(boundary_path)
        datasets.extend(boundary)

        # Validate decoded data.
        validate.validate_forecast(
            pressure,
            boundary,
            expected_time,
            forecast_hour
        )

        # Transform data into database-ready records.
        grid_record = transform.transform_grid(
            pressure[0]
        )

        pressure_records = transform.transform_pressure(
            pressure,
            forecast_hour
        )

        boundary_records = transform.transform_boundary(
            boundary,
            forecast_hour
        )

        # Insert transformed records.
        load_records(
            connection,
            grid_record,
            pressure_records,
            boundary_records
        )

    finally:

        # Release decoded datasets, even if loading fails.
        for dataset in datasets:
            dataset.close()


def main():

    parser = argparse.ArgumentParser(
        description="Load a validated RRFS forecast into PostgreSQL."
    )

    parser.add_argument("initialization_time")

    parser.add_argument(
        "forecast_hour",
        type=int
    )

    args = parser.parse_args()

    if (
        args.forecast_hour < 0
        or args.forecast_hour > 48
        or args.forecast_hour % 3 != 0
    ):
        parser.error(
            "Forecast hour must be between 0 and 48 "
            "in 3-hour intervals."
        )

    data_dir = Path(__file__).resolve().parent

    password = getpass("PostgreSQL password: ")

    with psycopg.connect(
        host="localhost",
        port=5432,
        dbname="atmo3d",
        user="atmo3d_user",
        password=password
    ) as connection:

        print("Connected to PostgreSQL.")
        print("Processing forecast data...")

        load_files(
            connection,
            data_dir / "rrfs_pressure.grib2",
            data_dir / "rrfs_boundary.grib2",
            args.initialization_time,
            args.forecast_hour
        )

        print("Forecast successfully loaded.")


if __name__ == "__main__":
    main()