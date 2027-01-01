"""Transform validated RRFS datasets into database-ready records."""

import numpy as np

from ingestion import validate


def serialize_array(array, dtype="<f4"):
    """Convert a two-dimensional Xarray field into row-major bytes."""

    if array.dims != ("y", "x"):
        raise ValueError("Expected dimensions (y, x).")

    values = array.values
    target_dtype = np.dtype(dtype)

    if not np.issubdtype(values.dtype, np.floating):
        raise ValueError("Expected floating-point data.")

    if not np.can_cast(
        values.dtype, target_dtype, casting="safe"
    ):
        raise ValueError("Conversion would reduce numerical precision.")

    return values.astype(
        target_dtype, copy=False
    ).tobytes(order="C")


def transform_grid(dataset):
    """Create a record for the geographic grid table."""

    return (
        1,
        int(dataset.sizes["x"]),
        int(dataset.sizes["y"]),
        serialize_array(dataset.latitude, dtype="<f8"),
        serialize_array(dataset.longitude, dtype="<f8"),
    )


def transform_pressure(datasets, step):
    """Generate one database record per pressure level."""

    fields = validate.validate_variables(
        datasets,
        validate.PRESSURE_UNITS
    )

    for pressure in reversed(validate.EXPECTED_PRESSURE_LEVELS):

        level = int(pressure)

        yield (
            step,
            level,
            serialize_array(
                fields["t"].sel(isobaricInhPa=level)
            ),
            serialize_array(
                fields["gh"].sel(isobaricInhPa=level)
            ),
            serialize_array(
                fields["u"].sel(isobaricInhPa=level)
            ),
            serialize_array(
                fields["v"].sel(isobaricInhPa=level)
            ),
            serialize_array(
                fields["wz"].sel(isobaricInhPa=level)
            ),
        )


def transform_boundary(datasets, step):
    """Create records for each boundary data table."""

    fields = validate.validate_variables(
        datasets,
        validate.BOUNDARY_UNITS
    )

    return {
        "surface_data": (
            step,
            serialize_array(fields["sp"]),
            serialize_array(fields["orog"]),
        ),

        "data_2m": (
            step,
            serialize_array(fields["t2m"]),
        ),

        "data_10m": (
            step,
            serialize_array(fields["u10"]),
            serialize_array(fields["v10"]),
        ),

        "tropopause_data": (
            step,
            serialize_array(fields["trpp"]),
            serialize_array(fields["gh"]),
            serialize_array(fields["t"]),
            serialize_array(fields["u"]),
            serialize_array(fields["v"]),
        ),
    }