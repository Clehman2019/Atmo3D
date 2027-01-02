"""Unit tests for the RRFS ETL pipeline."""

from unittest.mock import MagicMock, Mock, call

import pytest

from ingestion import pipeline
from ingestion import download


def test_forecast_hours():

    assert len(pipeline.FORECAST_HOURS) == 17

    assert pipeline.FORECAST_HOURS == tuple(
        range(0, 49, 3)
    )


def test_download_forecast(monkeypatch, tmp_path):

    downloader = Mock()

    monkeypatch.setattr(
        download,
        "download_grib",
        downloader
    )

    pressure, boundary = download.download_forecast(
        "20261230",
        "12",
        6,
        tmp_path
    )

    assert pressure == tmp_path / "rrfs_pressure.grib2"
    assert boundary == tmp_path / "rrfs_boundary.grib2"

    base_url = f"{download.BASE_URL}/rrfs.20261230/12"

    downloader.assert_has_calls([
        call(
            f"{base_url}/rrfs.t12z.prslev.3km.f006.conus.grib2",
            pressure,
            download.select_pressure_field
        ),
        call(
            f"{base_url}/rrfs.t12z.2dfld.3km.f006.conus.grib2",
            boundary,
            download.select_boundary_field
        )
    ])

    assert downloader.call_count == 2


def test_clear_forecast():

    connection = MagicMock()

    cursor = (
        connection.cursor.return_value
        .__enter__.return_value
    )

    pipeline.clear_forecast(connection)

    assert cursor.execute.call_args_list == [
        call("DELETE FROM pressure_data"),
        call("DELETE FROM surface_data"),
        call("DELETE FROM data_2m"),
        call("DELETE FROM data_10m"),
        call("DELETE FROM tropopause_data")
    ]


def test_complete_pipeline(monkeypatch, tmp_path):

    connection = MagicMock()

    downloader = Mock(
        return_value=("pressure.grib2", "boundary.grib2")
    )

    loader = Mock()

    monkeypatch.setattr(
        pipeline.download,
        "download_forecast",
        downloader
    )

    monkeypatch.setattr(
        pipeline.load,
        "load_files",
        loader
    )

    # Verify all downloads finish before database changes.
    transaction = connection.transaction.return_value

    def begin_transaction():

        assert downloader.call_count == 17
        assert loader.call_count == 0

        return transaction

    connection.transaction.side_effect = begin_transaction

    pipeline.run_pipeline(
        connection,
        "2026-12-30T12:00:00",
        tmp_path
    )

    assert downloader.call_count == 17
    assert loader.call_count == 17

    connection.transaction.assert_called_once()

    assert downloader.call_args_list == [
        call("20261230", "12", step, tmp_path / f"{step:03d}")
        for step in range(0, 49, 3)
    ]

    assert [
        invocation.args[-1]
        for invocation in loader.call_args_list
    ] == list(range(0, 49, 3))


def test_download_failure(monkeypatch, tmp_path):

    connection = MagicMock()

    # Simulate failure during the final download.
    downloader = Mock(
        side_effect=[
            ("pressure.grib2", "boundary.grib2")
        ] * 16 + [
            RuntimeError("Download failed.")
        ]
    )

    loader = Mock()

    monkeypatch.setattr(
        pipeline.download,
        "download_forecast",
        downloader
    )

    monkeypatch.setattr(
        pipeline.load,
        "load_files",
        loader
    )

    with pytest.raises(RuntimeError):

        pipeline.run_pipeline(
            connection,
            "2026-12-30T12:00:00",
            tmp_path
        )

    # Verify the database was never accessed.
    connection.transaction.assert_not_called()
    connection.cursor.assert_not_called()
    loader.assert_not_called()


def test_loading_failure(monkeypatch, tmp_path):

    connection = MagicMock()

    monkeypatch.setattr(
        pipeline.download,
        "download_forecast",
        Mock(
            return_value=("pressure.grib2", "boundary.grib2")
        )
    )

    # Simulate failure while loading the final forecast hour.
    loader = Mock(
        side_effect=[None] * 16 + [
            RuntimeError("Loading failed.")
        ]
    )

    monkeypatch.setattr(
        pipeline.load,
        "load_files",
        loader
    )

    with pytest.raises(RuntimeError):

        pipeline.run_pipeline(
            connection,
            "2026-12-30T12:00:00",
            tmp_path
        )

    assert loader.call_count == 17

    transaction = connection.transaction.return_value

    # Verify the transaction receives the exception.
    assert transaction.__exit__.call_args.args[0] is RuntimeError


def test_invalid_model_cycle(tmp_path):

    connection = MagicMock()

    with pytest.raises(ValueError):

        pipeline.run_pipeline(
            connection,
            "2026-12-30T05:00:00",
            tmp_path
        )

    connection.transaction.assert_not_called()