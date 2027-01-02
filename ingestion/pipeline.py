"""Orchestrate the complete RRFS ETL pipeline."""

import argparse
import tempfile
from datetime import datetime
from pathlib import Path
from getpass import getpass

import psycopg

from ingestion import download
from ingestion import load


FORECAST_HOURS = tuple(range(0, 49, 3))

FORECAST_TABLES = (
    "pressure_data",
    "surface_data",
    "data_2m",
    "data_10m",
    "tropopause_data"
)


def clear_forecast(connection):
    """Remove previous forecast records, preserving the grid."""

    with connection.cursor() as cursor:

        for table in FORECAST_TABLES:

            cursor.execute(
                f"DELETE FROM {table}"
            )


def run_pipeline(connection, initialization_time, work_dir):
    """Download and atomically replace a complete RRFS forecast."""

    run_time = datetime.strptime(
        initialization_time,
        "%Y-%m-%dT%H:%M:%S"
    )

    if (
        run_time.hour not in (0, 6, 12, 18)
        or run_time.minute != 0
        or run_time.second != 0
    ):
        raise ValueError("Invalid model initialization cycle.")

    date = run_time.strftime("%Y%m%d")
    cycle = run_time.strftime("%H")

    work_dir = Path(work_dir)

    downloaded = []

    # Phase 1: Download the entire forecast.
    for step in FORECAST_HOURS:

        print(f"Downloading forecast hour {step}...")

        pressure_path, boundary_path = (
            download.download_forecast(
                date,
                cycle,
                step,
                work_dir / f"{step:03d}"
            )
        )

        downloaded.append(
            (step, pressure_path, boundary_path)
        )

    # Phase 2: Replace the previous forecast atomically.
    with connection.transaction():

        print("Removing previous forecast records...")

        clear_forecast(connection)

        for step, pressure_path, boundary_path in downloaded:

            print(f"Processing forecast hour {step}...")

            load.load_files(
                connection,
                pressure_path,
                boundary_path,
                initialization_time,
                step
            )

    print("Complete model run successfully loaded.")


def main():

    parser = argparse.ArgumentParser(
        description="Run the complete RRFS ETL pipeline."
    )

    parser.add_argument(
        "initialization_time",
        help="UTC model initialization time."
    )

    args = parser.parse_args()

    password = getpass("PostgreSQL password: ")

    data_dir = Path(__file__).resolve().parent

    with psycopg.connect(
        host="localhost",
        port=5432,
        dbname="atmo3d",
        user="atmo3d_user",
        password=password,
        autocommit=True
    ) as connection:

        with tempfile.TemporaryDirectory(
            prefix="rrfs_",
            dir=data_dir
        ) as work_dir:

            run_pipeline(
                connection,
                args.initialization_time,
                work_dir
            )


if __name__ == "__main__":
    main()