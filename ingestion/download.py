import requests
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Model configuration
DATE = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y%m%d")
CYCLE = "12"
FORECAST_HOUR = "006"

BASE_URL = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/rrfs/prod"
MODEL_URL = f"{BASE_URL}/rrfs.{DATE}/{CYCLE}"

OUTPUT_DIR = Path(__file__).resolve().parent

# Pressure-level configuration
MIN_PRESSURE = 100
MAX_PRESSURE = 1000

PRESSURE_VARIABLES = {
    "TMP",
    "HGT",
    "UGRD",
    "VGRD",
    "DZDT"
}

# Surface and tropopause configuration
BOUNDARY_FIELDS = {
    ("PRES", "surface"),
    ("HGT", "surface"),
    ("TMP", "2 m above ground"),
    ("UGRD", "10 m above ground"),
    ("VGRD", "10 m above ground"),

    ("PRES", "tropopause"),
    ("HGT", "tropopause"),
    ("TMP", "tropopause"),
    ("UGRD", "tropopause"),
    ("VGRD", "tropopause")
}


def select_pressure_field(variable, level):
    if variable not in PRESSURE_VARIABLES:
        return False

    parts = level.split()

    if len(parts) != 2 or parts[1] != "mb":
        return False

    try:
        pressure = float(parts[0])
    except ValueError:
        return False

    return MIN_PRESSURE <= pressure <= MAX_PRESSURE


def select_boundary_field(variable, level):
    return (variable, level) in BOUNDARY_FIELDS


def download_grib(url, output_path, select_field):

    # Retrieve the index file
    response = requests.get(url + ".idx", timeout=60)
    response.raise_for_status()

    # Organize GRIB records by their starting byte
    records = {}

    for line in response.text.splitlines():
        parts = line.split(":")

        if len(parts) < 5 or not parts[1].isdigit():
            continue

        offset = int(parts[1])
        variable = parts[3]
        level = parts[4]

        records.setdefault(offset, []).append((variable, level))

    offsets = sorted(records)

    if not offsets:
        raise ValueError("No valid GRIB index records found.")

    selected_ranges = []

    # Determine which byte ranges to download
    for i, start in enumerate(offsets):

        if any(select_field(var, lev) for var, lev in records[start]):

            end = offsets[i + 1] - 1 if i + 1 < len(offsets) else None

            selected_ranges.append((start, end))

            print("Selected:", records[start])

    if not selected_ranges:
        raise ValueError("No matching GRIB fields found.")

    # Download selected GRIB records
    temporary_path = output_path.with_suffix(".part.grib2")

    with open(temporary_path, "wb") as file:

        for start, end in selected_ranges:

            byte_range = f"bytes={start}-{end if end is not None else ''}"

            headers = {
                "Range": byte_range
            }

            with requests.get(
                url,
                headers=headers,
                stream=True,
                timeout=120
            ) as response:

                response.raise_for_status()

                if response.status_code != 206:
                    raise RuntimeError("Server did not honor byte-range request.")

                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    file.write(chunk)

    temporary_path.replace(output_path)

    print(f"Download complete: {output_path}")


def download_forecast(date, cycle, forecast_hour, output_dir):
    """Download both GRIB2 products for one forecast hour."""

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    forecast = f"{forecast_hour:03d}"

    model_url = (
        f"{BASE_URL}/rrfs.{date}/{cycle}"
    )

    pressure_filename = (
        f"rrfs.t{cycle}z.prslev.3km.f{forecast}.conus.grib2"
    )

    boundary_filename = (
        f"rrfs.t{cycle}z.2dfld.3km.f{forecast}.conus.grib2"
    )

    pressure_path = output_dir / "rrfs_pressure.grib2"
    boundary_path = output_dir / "rrfs_boundary.grib2"

    download_grib(
        f"{model_url}/{pressure_filename}",
        pressure_path,
        select_pressure_field
    )

    download_grib(
        f"{model_url}/{boundary_filename}",
        boundary_path,
        select_boundary_field
    )

    return pressure_path, boundary_path


def main():

    download_forecast(
        DATE,
        CYCLE,
        int(FORECAST_HOUR),
        OUTPUT_DIR
    )


if __name__ == "__main__":
    main()