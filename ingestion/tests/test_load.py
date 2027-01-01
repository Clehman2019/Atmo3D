"""Unit tests for database loading."""

from unittest.mock import MagicMock, call

import pytest

from ingestion import load


def test_load_grid():

    cursor = MagicMock()
    cursor.rowcount = 1

    record = (1, 1799, 1059, b"lat", b"lon")

    load.load_grid(cursor, record)

    cursor.execute.assert_called_once_with(
        load.GRID_INSERT,
        record
    )


def test_existing_grid_matches():

    cursor = MagicMock()
    cursor.rowcount = 0

    record = (1, 1799, 1059, b"lat", b"lon")

    cursor.fetchone.return_value = record

    load.load_grid(cursor, record)

    assert cursor.execute.call_count == 2


def test_existing_grid_mismatch():

    cursor = MagicMock()
    cursor.rowcount = 0

    cursor.fetchone.return_value = (
        1, 1799, 1059, b"different", b"lon"
    )

    record = (1, 1799, 1059, b"lat", b"lon")

    with pytest.raises(ValueError):
        load.load_grid(cursor, record)


def test_load_pressure():

    cursor = MagicMock()

    records = [
        (6, 1000, b"t", b"gh", b"u", b"v", b"wz"),
        (6, 975, b"t", b"gh", b"u", b"v", b"wz")
    ]

    load.load_pressure(cursor, records)

    cursor.execute.assert_has_calls([
        call(load.PRESSURE_INSERT, records[0]),
        call(load.PRESSURE_INSERT, records[1])
    ])

    assert cursor.execute.call_count == 2


def test_load_boundary():

    cursor = MagicMock()

    records = {
        "surface_data": (6, b"sp", b"orog"),
        "data_2m": (6, b"t2m"),
        "data_10m": (6, b"u10", b"v10"),
        "tropopause_data": (
            6, b"trpp", b"gh", b"t", b"u", b"v"
        )
    }

    load.load_boundary(cursor, records)

    assert cursor.execute.call_count == 4

    for table, query in load.BOUNDARY_INSERTS.items():

        cursor.execute.assert_any_call(
            query,
            records[table]
        )


def test_load_records():

    connection = MagicMock()

    cursor = (
        connection.cursor.return_value
        .__enter__.return_value
    )

    cursor.rowcount = 1

    grid = (1, 1799, 1059, b"lat", b"lon")

    pressure = [
        (
            6, level,
            b"t", b"gh", b"u", b"v", b"wz"
        )
        for level in range(1000, 99, -25)
    ]

    boundary = {
        "surface_data": (6, b"sp", b"orog"),
        "data_2m": (6, b"t2m"),
        "data_10m": (6, b"u10", b"v10"),
        "tropopause_data": (
            6, b"trpp", b"gh", b"t", b"u", b"v"
        )
    }

    load.load_records(
        connection,
        grid,
        pressure,
        boundary
    )

    connection.transaction.assert_called_once()

    assert cursor.execute.call_count == 42


def test_load_failure_propagates():

    connection = MagicMock()

    cursor = (
        connection.cursor.return_value
        .__enter__.return_value
    )

    cursor.execute.side_effect = RuntimeError(
        "Database insertion failed."
    )

    with pytest.raises(RuntimeError):
        load.load_records(
            connection,
            (1, 1799, 1059, b"lat", b"lon"),
            [],
            {}
        )

    # Verify the transaction receives the exception.
    transaction = connection.transaction.return_value

    assert transaction.__exit__.call_args.args[0] is RuntimeError