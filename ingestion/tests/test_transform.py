"""Unit tests for RRFS data transformation."""

import numpy as np
import pytest
import xarray as xr

from ingestion import transform
from ingestion import validate


def test_serialize_array():

    values = np.array(
        [[1.0, 2.0], [3.0, 4.0]],
        dtype=np.float32
    )

    array = xr.DataArray(values, dims=("y", "x"))

    result = transform.serialize_array(array)

    assert isinstance(result, bytes)
    assert len(result) == 16

    restored = np.frombuffer(
        result, dtype="<f4"
    ).reshape(2, 2)

    np.testing.assert_array_equal(restored, values)


def test_row_major_order():

    array = xr.DataArray(
        np.array([[1, 2], [3, 4]], dtype=np.float32),
        dims=("y", "x")
    )

    result = transform.serialize_array(array)

    restored = np.frombuffer(result, dtype="<f4")

    np.testing.assert_array_equal(
        restored, [1, 2, 3, 4]
    )


def test_preserve_missing_values():

    array = xr.DataArray(
        np.array([[1.0, np.nan]], dtype=np.float32),
        dims=("y", "x")
    )

    result = transform.serialize_array(array)

    restored = np.frombuffer(result, dtype="<f4")

    assert np.isnan(restored[1])


def test_invalid_dimensions():

    array = xr.DataArray(
        np.ones((2, 2), dtype=np.float32),
        dims=("x", "y")
    )

    with pytest.raises(ValueError):
        transform.serialize_array(array)


def test_precision_loss_rejected():

    array = xr.DataArray(
        np.ones((2, 2), dtype=np.float64),
        dims=("y", "x")
    )

    with pytest.raises(ValueError):
        transform.serialize_array(array)


def test_transform_grid():

    latitude = np.array(
        [[40.123456789, 41.123456789]],
        dtype=np.float64
    )

    longitude = np.array(
        [[-77.123456789, -78.123456789]],
        dtype=np.float64
    )

    dataset = xr.Dataset(
        coords={
            "latitude": (("y", "x"), latitude),
            "longitude": (("y", "x"), longitude),
        }
    )

    record = transform.transform_grid(dataset)

    assert record[:3] == (1, 2, 1)

    np.testing.assert_array_equal(
        np.frombuffer(record[3], dtype="<f8"),
        latitude.ravel()
    )

    np.testing.assert_array_equal(
        np.frombuffer(record[4], dtype="<f8"),
        longitude.ravel()
    )


def test_transform_pressure():

    levels = validate.EXPECTED_PRESSURE_LEVELS

    dataset = xr.Dataset(
        {
            name: (
                ("isobaricInhPa", "y", "x"),
                np.full((37, 2, 3), value, dtype=np.float32)
            )
            for value, name in enumerate(
                ("t", "gh", "u", "v", "wz"), start=1
            )
        },
        coords={"isobaricInhPa": levels}
    )

    records = list(
        transform.transform_pressure([dataset], 6)
    )

    assert len(records) == 37

    assert records[0][:2] == (6, 1000)
    assert records[-1][:2] == (6, 100)

    for record in records:

        assert len(record) == 7

        for expected, field in enumerate(
            record[2:], start=1
        ):
            assert len(field) == 24

            assert np.all(
                np.frombuffer(field, dtype="<f4")
                == expected
            )


def test_transform_boundary():

    names = (
        "sp", "orog", "t2m", "u10", "v10",
        "trpp", "gh", "t", "u", "v"
    )

    dataset = xr.Dataset({
        name: (
            ("y", "x"),
            np.full((2, 3), value, dtype=np.float32)
        )
        for value, name in enumerate(names, start=1)
    })

    records = transform.transform_boundary(
        [dataset], 6
    )

    expected = {
        "surface_data": (1, 2),
        "data_2m": (3,),
        "data_10m": (4, 5),
        "tropopause_data": (6, 7, 8, 9, 10),
    }

    assert set(records) == set(expected)

    for table, values in expected.items():

        record = records[table]

        assert record[0] == 6
        assert len(record) == len(values) + 1

        for field, value in zip(record[1:], values):

            assert np.all(
                np.frombuffer(field, dtype="<f4")
                == value
            )