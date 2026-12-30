"""Validate decoded RRFS CONUS forecast data before ingestion."""

import argparse
from pathlib import Path

import numpy as np


# Expected horizontal grid dimensions
EXPECTED_NX = 1799
EXPECTED_NY = 1059

# Expected pressure levels: 100 to 1000 hPa every 25 hPa
PRESSURE_COORD = "isobaricInhPa"
EXPECTED_PRESSURE_LEVELS = np.arange(100, 1001, 25)

# Required pressure variables and their units
PRESSURE_UNITS = {
    "t": "K",
    "u": "m s**-1",
    "v": "m s**-1",
    "gh": "gpm",
    "r": "%",
    "wz": "m s**-1",
}

# Required boundary variables:
# (units, vertical coordinate, level)
BOUNDARY_FIELDS = {
    "u10": ("m s**-1", "heightAboveGround", 10),
    "v10": ("m s**-1", "heightAboveGround", 10),
    "t2m": ("K", "heightAboveGround", 2),
    "r2": ("%", "heightAboveGround", 2),
    "sp": ("Pa", "surface", 0),
    "orog": ("m", "surface", 0),
    "t": ("K", "tropopause", 0),
    "u": ("m s**-1", "tropopause", 0),
    "v": ("m s**-1", "tropopause", 0),
    "gh": ("gpm", "tropopause", 0),
    "trpp": ("Pa", "tropopause", 0),
}

BOUNDARY_UNITS = {
    name: field[0]
    for name, field in BOUNDARY_FIELDS.items()
}

BOUNDARY_VARIABLES = set(BOUNDARY_FIELDS)


def validate_dimensions(dataset):
    """Check the horizontal dimensions of a decoded dataset."""

    for dimension, expected in (
        ("x", EXPECTED_NX),
        ("y", EXPECTED_NY),
    ):
        actual = dataset.sizes.get(dimension)

        if actual != expected:
            raise ValueError(
                f"Invalid {dimension} dimension: "
                f"expected {expected}, got {actual}."
            )


def validate_variables(datasets, expected_variables):
    """Collect required variables and detect missing or duplicate fields."""

    variables = {}

    for dataset in datasets:

        for name in dataset.data_vars:

            if name not in expected_variables:
                continue

            if name in variables:
                raise ValueError(f"Duplicate variable: {name}.")

            variables[name] = dataset[name]

    missing = set(expected_variables) - variables.keys()

    if missing:
        raise ValueError(f"Missing variables: {sorted(missing)}")

    return variables


def validate_pressure_levels(variables):
    """Check the vertical coordinate of every pressure-level variable."""

    for name, variable in variables.items():

        if variable.dims != (PRESSURE_COORD, "y", "x"):
            raise ValueError(
                f"{name}: invalid pressure variable dimensions."
            )

        if variable.attrs.get("GRIB_typeOfLevel") != PRESSURE_COORD:
            raise ValueError(f"{name}: invalid pressure level type.")

        if PRESSURE_COORD not in variable.coords:
            raise ValueError(f"{name}: missing pressure coordinate.")

        pressure = variable.coords[PRESSURE_COORD]

        if pressure.dims != (PRESSURE_COORD,):
            raise ValueError(
                f"{name}: invalid pressure coordinate dimensions."
            )

        if pressure.attrs.get("units") != "hPa":
            raise ValueError(
                f"{name}: pressure coordinate must use hPa."
            )

        # Sorting allows either ascending or descending pressure order.
        if not np.array_equal(
            np.sort(pressure.values),
            EXPECTED_PRESSURE_LEVELS
        ):
            raise ValueError(
                f"{name}: missing or unexpected pressure levels."
            )


def validate_boundary_levels(variables):
    """Check that boundary fields belong to the correct vertical level."""

    for name, (_, level_type, level_value) in BOUNDARY_FIELDS.items():

        variable = variables[name]

        if variable.dims != ("y", "x"):
            raise ValueError(
                f"{name}: invalid boundary variable dimensions."
            )

        if variable.attrs.get("GRIB_typeOfLevel") != level_type:
            raise ValueError(f"{name}: invalid boundary level type.")

        coordinate = variable.coords.get(level_type)

        if (
            coordinate is None
            or coordinate.ndim != 0
            or coordinate.values != level_value
        ):
            raise ValueError(
                f"{name}: expected {level_type}={level_value}."
            )

        if (
            level_type == "heightAboveGround"
            and coordinate.attrs.get("units") != "m"
        ):
            raise ValueError(
                f"{name}: height coordinate must use m."
            )


def validate_units(variables, expected_units):
    """Check the units of each required meteorological variable."""

    for name, expected in expected_units.items():

        actual = variables[name].attrs.get("units")

        if actual != expected:
            raise ValueError(
                f"{name}: invalid units: "
                f"expected {expected!r}, got {actual!r}."
            )


def validate_forecast_metadata(dataset, expected_time, forecast_hour):
    """Check model initialization time, forecast step, and valid time."""

    time = np.datetime64(expected_time, "ns")
    step = np.timedelta64(forecast_hour, "h")

    expected = {
        "time": time,
        "step": step,
        "valid_time": time + step,
    }

    for name, value in expected.items():

        coordinate = dataset.coords.get(name)

        if (
            coordinate is None
            or coordinate.ndim != 0
            or not np.array_equal(coordinate.values, value)
        ):
            raise ValueError(
                f"Invalid forecast metadata: {name}, "
                f"expected {value}."
            )


def validate_grid_alignment(datasets):
    """Verify that all datasets share the same geographic grid."""

    reference = None

    for dataset in datasets:

        grid = []

        for name in ("latitude", "longitude"):

            coordinate = dataset.coords.get(name)

            if coordinate is None or coordinate.dims != ("y", "x"):
                raise ValueError(
                    f"Missing or invalid {name} coordinate."
                )

            values = coordinate.values

            if not np.isfinite(values).all():
                raise ValueError(
                    f"Non-finite {name} coordinate."
                )

            grid.append(values)

        # Use the first dataset as the reference grid.
        if reference is None:

            reference = grid

        else:

            for name, actual, expected in zip(
                ("latitude", "longitude"),
                grid,
                reference
            ):
                if not np.array_equal(actual, expected):
                    raise ValueError(
                        f"Grid alignment failure: {name}."
                    )


def validate_data_integrity(variables):
    """
    Read weather values and detect numerical integrity problems.

    Pressure variables are read one layer at a time to limit memory use.
    Partial missing values are counted rather than removed.
    """

    missing_counts = {}

    for name, variable in variables.items():

        missing_count = 0

        if PRESSURE_COORD in variable.dims:
            indices = range(variable.sizes[PRESSURE_COORD])
        else:
            indices = [None]

        for index in indices:

            if index is None:
                layer = variable
                label = name

            else:
                layer = variable.isel({PRESSURE_COORD: index})
                level = layer.coords[PRESSURE_COORD].item()
                label = f"{name} at {level} hPa"

            # Force Xarray to read the numerical values.
            try:
                values = layer.values

            except Exception as error:
                raise ValueError(
                    f"Could not read {label}."
                ) from error

            if not np.issubdtype(values.dtype, np.floating):
                raise ValueError(
                    f"{label}: expected floating-point weather data."
                )

            if np.isinf(values).any():
                raise ValueError(
                    f"{label}: contains infinite values."
                )

            missing = np.count_nonzero(np.isnan(values))

            if missing == values.size:
                raise ValueError(
                    f"{label}: contains no valid values."
                )

            missing_count += int(missing)

        missing_counts[name] = missing_count

    return missing_counts


def validate_forecast(
    pressure_datasets,
    boundary_datasets,
    expected_time,
    forecast_hour
):
    """Run all validation checks for one RRFS forecast hour."""

    pressure_datasets = list(pressure_datasets)
    boundary_datasets = list(boundary_datasets)

    # Check dataset dimensions and forecast metadata.
    for dataset in pressure_datasets + boundary_datasets:

        validate_dimensions(dataset)

        validate_forecast_metadata(
            dataset,
            expected_time,
            forecast_hour
        )

    # Collect required variables.
    pressure = validate_variables(
        pressure_datasets,
        PRESSURE_UNITS
    )

    boundary = validate_variables(
        boundary_datasets,
        BOUNDARY_UNITS
    )

    # Validate vertical coordinates.
    validate_pressure_levels(pressure)
    validate_boundary_levels(boundary)

    # Validate meteorological units.
    validate_units(pressure, PRESSURE_UNITS)
    validate_units(boundary, BOUNDARY_UNITS)

    # Verify geographic alignment.
    validate_grid_alignment(
        pressure_datasets + boundary_datasets
    )

    # Read numerical data after metadata validation succeeds.
    return {
        "pressure": validate_data_integrity(pressure),
        "boundary": validate_data_integrity(boundary),
    }


def validate_files(
    pressure_path,
    boundary_path,
    expected_time,
    forecast_hour
):
    """Decode and validate GRIB2 files, then close the datasets."""

    from ingestion.decode import decode_grib

    datasets = []

    try:

        pressure = decode_grib(pressure_path)
        datasets.extend(pressure)

        boundary = decode_grib(boundary_path)
        datasets.extend(boundary)

        return validate_forecast(
            pressure,
            boundary,
            expected_time,
            forecast_hour
        )

    finally:

        for dataset in datasets:
            dataset.close()


def main():
    """Validate the locally downloaded GRIB2 files."""

    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "initialization_time",
        help="Requested UTC model run in ISO format."
    )

    parser.add_argument(
        "forecast_hour",
        type=int,
        help="Requested forecast hour."
    )

    args = parser.parse_args()

    if args.forecast_hour < 0:
        parser.error("forecast_hour cannot be negative.")

    data_dir = Path(__file__).resolve().parent

    print(
        "Validating metadata and reading weather values...",
        flush=True
    )

    counts = validate_files(
        data_dir / "rrfs_pressure.grib2",
        data_dir / "rrfs_boundary.grib2",
        args.initialization_time,
        args.forecast_hour
    )

    for product, variables in counts.items():

        print(f"\n{product.capitalize()} missing-value counts (NaNs):")

        for name, count in variables.items():
            print(f"  {name}: {count:,}")

    if any(
        count
        for variables in counts.values()
        for count in variables.values()
    ):
        print(
            "\nWarning: partial missing values detected; "
            "review the counts."
        )

    print("\nForecast validation passed under the current rules.")


if __name__ == "__main__":
    main()