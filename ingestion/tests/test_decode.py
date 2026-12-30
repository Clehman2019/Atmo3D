import pytest
from unittest.mock import patch
from ingestion.decode import decode_grib


def test_missing_file(tmp_path):
    """Verify that a nonexistent file raises FileNotFoundError."""

    file_path = tmp_path / "missing.grib2"

    with pytest.raises(FileNotFoundError):
        decode_grib(file_path)


def test_decode_existing_file(tmp_path):
    """Verify that the decoder calls cfgrib."""

    file_path = tmp_path / "test.grib2"
    file_path.touch()

    with patch("ingestion.decode.cfgrib.open_datasets") as mock:

        mock.return_value = ["example_dataset"]

        result = decode_grib(file_path)

        mock.assert_called_once_with(str(file_path))

        assert result == ["example_dataset"]