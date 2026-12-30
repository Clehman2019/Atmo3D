"""Unit tests for validation using artificial Xarray datasets."""

import numpy as np
import pytest
import xarray as xr

from ingestion import validate


RUN_TIME = np.datetime64("2026-12-29T12:00:00", "ns")
FORECAST_HOUR = 6


# Dimension tests

def test_valid_dimensions():

    dataset = xr.Dataset(
        coords={
            "x": np.arange(1799),
            "y": np.arange(1059)
        }
    )

    validate.validate_dimensions(dataset)


@pytest.mark.parametrize(
    "coords, message",
    [
        (
            {"x": np.arange(100), "y": np.arange(1059)},
            "Invalid x dimension"
        ),
        (
            {"x": np.arange(1799), "y": np.arange(100)},
            "Invalid y dimension"
        ),
        (
            {"x": np.arange(1799)},
            "Invalid y dimension"
        ),
    ]
)
def test_invalid_dimensions(coords, message):

    dataset = xr.Dataset(coords=coords)

    with pytest.raises(ValueError, match=message):
        validate.validate_dimensions(dataset)


# Required variable tests

def test_valid_variables():

    datasets = [
        xr.Dataset({"u10": 0.0, "v10": 0.0}),
        xr.Dataset({"t2m": 280.0}),
    ]

    fields = validate.validate_variables(
        datasets,
        {"u10", "v10", "t2m"}
    )

    assert set(fields) == {"u10", "v10", "t2m"}


def test_missing_variable():

    datasets = [xr.Dataset({"u10": 0.0})]

    with pytest.raises(ValueError, match="Missing variables"):

        validate.validate_variables(
            datasets,
            {"u10", "v10"}
        )


def test_empty_datasets():

    with pytest.raises(ValueError, match="Missing variables"):
        validate.validate_variables([], {"u10"})


def test_duplicate_variable():

    datasets = [
        xr.Dataset({"u10": 0.0}),
        xr.Dataset({"u10": 1.0})
    ]

    with pytest.raises(ValueError, match="Duplicate variable"):
        validate.validate_variables(datasets, {"u10"})


# Pressure-level tests

@pytest.fixture
def pressure_variable():
    """Create a small horizontal grid with all 37 pressure levels."""

    levels = np.arange(1000, 99, -25)

    return xr.DataArray(
        np.ones((37, 2, 3), dtype=np.float32),
        dims=("isobaricInhPa", "y", "x"),
        coords={
            "isobaricInhPa": (
                "isobaricInhPa",
                levels,
                {"units": "hPa"}
            )
        },
        attrs={
            "units": "K",
            "GRIB_typeOfLevel": "isobaricInhPa"
        }
    )


def test_valid_pressure_levels(pressure_variable):

    validate.validate_pressure_levels(
        {"t": pressure_variable}
    )


def test_ascending_pressure_levels(pressure_variable):

    ascending = pressure_variable.sortby("isobaricInhPa")

    validate.validate_pressure_levels({"t": ascending})


def test_missing_pressure_level(pressure_variable):

    variable = pressure_variable.isel(
        isobaricInhPa=slice(1, None)
    )

    with pytest.raises(
        ValueError,
        match="missing or unexpected pressure levels"
    ):
        validate.validate_pressure_levels({"t": variable})


def test_unexpected_pressure_level(pressure_variable):

    levels = pressure_variable.isobaricInhPa.values.copy()

    levels[-1] = 101

    variable = pressure_variable.assign_coords(
        isobaricInhPa=levels
    )

    variable.isobaricInhPa.attrs["units"] = "hPa"

    with pytest.raises(
        ValueError,
        match="missing or unexpected pressure levels"
    ):
        validate.validate_pressure_levels({"t": variable})


def test_duplicate_pressure_level(pressure_variable):

    levels = pressure_variable.isobaricInhPa.values.copy()

    levels[-1] = levels[-2]

    variable = pressure_variable.assign_coords(
        isobaricInhPa=levels
    )

    variable.isobaricInhPa.attrs["units"] = "hPa"

    with pytest.raises(
        ValueError,
        match="missing or unexpected pressure levels"
    ):
        validate.validate_pressure_levels({"t": variable})


def test_pressure_coordinate_units(pressure_variable):

    pressure_variable.isobaricInhPa.attrs["units"] = "Pa"

    with pytest.raises(
        ValueError,
        match="pressure coordinate must use hPa"
    ):
        validate.validate_pressure_levels(
            {"t": pressure_variable}
        )


def test_invalid_pressure_variable_dimensions(pressure_variable):

    variable = pressure_variable.isel(isobaricInhPa=0)

    with pytest.raises(
        ValueError,
        match="invalid pressure variable dimensions"
    ):
        validate.validate_pressure_levels({"t": variable})


# Unit validation tests

def test_valid_units():

    variable = xr.DataArray(
        280.0,
        attrs={"units": "K"}
    )

    validate.validate_units(
        {"t": variable},
        {"t": "K"}
    )


@pytest.mark.parametrize("unit", ["C", None])
def test_invalid_units(unit):

    variable = xr.DataArray(280.0)

    if unit is not None:
        variable.attrs["units"] = unit

    with pytest.raises(ValueError, match="invalid units"):

        validate.validate_units(
            {"t": variable},
            {"t": "K"}
        )


# Forecast metadata tests

@pytest.fixture
def forecast_dataset():

    return xr.Dataset(
        coords={
            "time": RUN_TIME,
            "step": np.timedelta64(6, "h"),
            "valid_time": RUN_TIME + np.timedelta64(6, "h"),
        }
    )


def test_valid_forecast_metadata(forecast_dataset):

    validate.validate_forecast_metadata(
        forecast_dataset,
        RUN_TIME,
        6
    )


@pytest.mark.parametrize(
    "coordinate, value",
    [
        ("time", RUN_TIME + np.timedelta64(1, "h")),
        ("step", np.timedelta64(5, "h")),
        ("valid_time", RUN_TIME + np.timedelta64(7, "h")),
    ]
)
def test_invalid_forecast_metadata(
    forecast_dataset,
    coordinate,
    value
):

    dataset = forecast_dataset.assign_coords(
        {coordinate: value}
    )

    with pytest.raises(ValueError, match=coordinate):

        validate.validate_forecast_metadata(
            dataset,
            RUN_TIME,
            6
        )


def test_missing_forecast_metadata(forecast_dataset):

    dataset = forecast_dataset.drop_vars("step")

    with pytest.raises(ValueError, match="step"):

        validate.validate_forecast_metadata(
            dataset,
            RUN_TIME,
            6
        )


# Geographic alignment tests

@pytest.fixture
def geographic_grid():

    return xr.Dataset(
        coords={
            "latitude": (
                ("y", "x"),
                [
                    [40.0, 40.1, 40.2],
                    [41.0, 41.1, 41.2]
                ]
            ),
            "longitude": (
                ("y", "x"),
                [
                    [280.0, 281.0, 282.0],
                    [280.1, 281.1, 282.1]
                ]
            ),
        }
    )


def test_valid_grid_alignment(geographic_grid):

    validate.validate_grid_alignment(
        [geographic_grid, geographic_grid.copy()]
    )


@pytest.mark.parametrize(
    "coordinate",
    ["latitude", "longitude"]
)
def test_grid_mismatch(geographic_grid, coordinate):

    shifted = geographic_grid.copy(deep=True)

    shifted.coords[coordinate].values[0, 0] += 0.01

    with pytest.raises(
        ValueError,
        match=f"Grid alignment failure: {coordinate}"
    ):
        validate.validate_grid_alignment(
            [geographic_grid, shifted]
        )


def test_missing_grid_coordinate(geographic_grid):

    dataset = geographic_grid.drop_vars("longitude")

    with pytest.raises(
        ValueError,
        match="Missing or invalid longitude"
    ):
        validate.validate_grid_alignment([dataset])


def test_nonfinite_grid_coordinate(geographic_grid):

    geographic_grid.latitude.values[0, 0] = np.nan

    with pytest.raises(
        ValueError,
        match="Non-finite latitude"
    ):
        validate.validate_grid_alignment([geographic_grid])


# Numerical integrity tests

def test_valid_numerical_data(pressure_variable):

    counts = validate.validate_data_integrity(
        {"t": pressure_variable}
    )

    assert counts == {"t": 0}


def test_partial_missing_data_preserved(pressure_variable):

    pressure_variable.values[0, 0, 0] = np.nan

    counts = validate.validate_data_integrity(
        {"t": pressure_variable}
    )

    assert counts == {"t": 1}

    assert np.isnan(
        pressure_variable.values[0, 0, 0]
    )


def test_infinite_data(pressure_variable):

    pressure_variable.values[0, 0, 0] = np.inf

    with pytest.raises(ValueError, match="infinite values"):

        validate.validate_data_integrity(
            {"t": pressure_variable}
        )


def test_all_missing_pressure_layer(pressure_variable):

    pressure_variable.values[0, :, :] = np.nan

    with pytest.raises(
        ValueError,
        match="contains no valid values"
    ):
        validate.validate_data_integrity(
            {"t": pressure_variable}
        )


def test_all_missing_boundary_field():

    variable = xr.DataArray(
        np.full((2, 3), np.nan),
        dims=("y", "x")
    )

    with pytest.raises(
        ValueError,
        match="contains no valid values"
    ):
        validate.validate_data_integrity({"sp": variable})


def test_unreadable_data():

    class UnreadableField:

        dims = ("y", "x")

        @property
        def values(self):
            raise OSError("Cannot read data.")

    with pytest.raises(
        ValueError,
        match="Could not read sp"
    ):
        validate.validate_data_integrity(
            {"sp": UnreadableField()}
        )


# Complete forecast validation tests

@pytest.fixture
def synthetic_forecast(
    geographic_grid,
    forecast_dataset,
    monkeypatch
):
    """Create an artificial forecast using a small horizontal grid."""

    # Override grid dimensions for lightweight unit testing.
    monkeypatch.setattr(validate, "EXPECTED_NX", 3)
    monkeypatch.setattr(validate, "EXPECTED_NY", 2)

    common = xr.merge(
        [geographic_grid, forecast_dataset]
    )

    pressure_data = {
        name: (
            ("isobaricInhPa", "y", "x"),
            np.ones((37, 2, 3), dtype=np.float32),
            {
                "units": unit,
                "GRIB_typeOfLevel": "isobaricInhPa"
            },
        )
        for name, unit in {
            "t": "K",
            "u": "m s**-1",
            "v": "m s**-1",
            "gh": "gpm",
            "wz": "m s**-1",
        }.items()
    }

    pressure = common.assign_coords(
        isobaricInhPa=(
            "isobaricInhPa",
            np.arange(1000, 99, -25),
            {"units": "hPa"}
        )
    ).assign(pressure_data)

    groups = [
        (
            "heightAboveGround", 10, "m",
            {"u10": "m s**-1", "v10": "m s**-1"}
        ),
        (
            "heightAboveGround", 2, "m",
            {"t2m": "K"}
        ),
        (
            "surface", 0, "1",
            {"sp": "Pa", "orog": "m"}
        ),
        (
            "tropopause", 0, "1",
            {
                "t": "K",
                "u": "m s**-1",
                "v": "m s**-1",
                "gh": "gpm",
                "trpp": "Pa"
            }
        ),
    ]

    boundary = []

    for level_type, level, unit, fields in groups:

        dataset = common.assign_coords(
            {
                level_type: (
                    (),
                    float(level),
                    {"units": unit}
                )
            }
        )

        dataset = dataset.assign({
            name: (
                ("y", "x"),
                np.ones((2, 3), dtype=np.float32),
                {
                    "units": field_unit,
                    "GRIB_typeOfLevel": level_type
                },
            )
            for name, field_unit in fields.items()
        })

        boundary.append(dataset)

    return [pressure], boundary


def test_valid_boundary_levels(synthetic_forecast):

    _, boundary = synthetic_forecast

    fields = validate.validate_variables(
        boundary,
        validate.BOUNDARY_UNITS
    )

    validate.validate_boundary_levels(fields)


def test_wrong_boundary_height(synthetic_forecast):

    _, boundary = synthetic_forecast

    boundary[0] = boundary[0].assign_coords(
        heightAboveGround=20.0
    )

    fields = validate.validate_variables(
        boundary,
        validate.BOUNDARY_UNITS
    )

    with pytest.raises(
        ValueError,
        match="expected heightAboveGround=10"
    ):
        validate.validate_boundary_levels(fields)


def test_valid_complete_forecast(synthetic_forecast):

    pressure, boundary = synthetic_forecast

    result = validate.validate_forecast(
        pressure,
        boundary,
        RUN_TIME,
        FORECAST_HOUR
    )

    assert set(result["pressure"]) == {
        "t", "u", "v", "gh", "wz"
    }

    assert set(result["boundary"]) == {
        "u10", "v10", "t2m", "sp", "orog",
        "t", "u", "v", "gh", "trpp"
    }

    assert all(
        count == 0
        for product in result.values()
        for count in product.values()
    )


def test_complete_forecast_detects_missing_field(
    synthetic_forecast
):

    pressure, boundary = synthetic_forecast

    pressure[0] = pressure[0].drop_vars("wz")

    with pytest.raises(ValueError, match="Missing variables"):

        validate.validate_forecast(
            pressure,
            boundary,
            RUN_TIME,
            FORECAST_HOUR
        )


def test_complete_forecast_detects_grid_mismatch(
    synthetic_forecast
):

    pressure, boundary = synthetic_forecast

    boundary[0] = boundary[0].copy(deep=True)

    boundary[0].latitude.values[0, 0] += 0.01

    with pytest.raises(
        ValueError,
        match="Grid alignment failure"
    ):
        validate.validate_forecast(
            pressure,
            boundary,
            RUN_TIME,
            FORECAST_HOUR
        )


# Resource cleanup test

def test_close_datasets_when_second_file_fails(monkeypatch):

    from unittest.mock import Mock
    from ingestion import decode

    first = Mock()

    decoder = Mock(
        side_effect=[
            [first],
            OSError("File cannot be opened.")
        ]
    )

    monkeypatch.setattr(decode, "decode_grib", decoder)

    with pytest.raises(
        OSError,
        match="File cannot be opened"
    ):
        validate.validate_files(
            "pressure.grib2",
            "boundary.grib2",
            RUN_TIME,
            6
        )

    first.close.assert_called_once()
