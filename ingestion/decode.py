from pathlib import Path
import cfgrib

DATA_DIR = Path(__file__).resolve().parent


def decode_grib(file_path):
    """Open a GRIB2 file as a collection of Xarray datasets."""

    file_path = Path(file_path)

    # Verify that the file exists.
    if not file_path.is_file():
        raise FileNotFoundError(file_path)

    # Decode the GRIB2 file into Xarray datasets.
    return cfgrib.open_datasets(str(file_path))


def main():

    files = [
        "rrfs_pressure.grib2",
        "rrfs_boundary.grib2"
    ]

    for filename in files:

        print(f"\nDecoding {filename}")

        datasets = decode_grib(DATA_DIR / filename)

        try:
            # Display the structure of each dataset.
            for dataset in datasets:
                print(dataset)
        finally:
            # Close all datasets after inspection.
            for dataset in datasets:
                dataset.close()


if __name__ == "__main__":
    main()