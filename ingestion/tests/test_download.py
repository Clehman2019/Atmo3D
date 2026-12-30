from ingestion.download import (
    select_pressure_field,
    select_boundary_field
)


# Pressure field tests

def test_valid_pressure_field():
    assert select_pressure_field("TMP", "850 mb") is True


def test_vertical_velocity():
    assert select_pressure_field("DZDT", "500 mb") is True


def test_invalid_variable():
    assert select_pressure_field("APCP", "850 mb") is False


def test_minimum_pressure():
    assert select_pressure_field("TMP", "100 mb") is True


def test_maximum_pressure():
    assert select_pressure_field("TMP", "1000 mb") is True


def test_pressure_outside_range():
    assert select_pressure_field("TMP", "50 mb") is False
    assert select_pressure_field("TMP", "1025 mb") is False


def test_invalid_level_format():
    assert select_pressure_field("TMP", "surface") is False
    assert select_pressure_field("TMP", "abc mb") is False
    assert select_pressure_field("TMP", "") is False


# Boundary field tests

def test_surface_pressure():
    assert select_boundary_field("PRES", "surface") is True


def test_tropopause_pressure():
    assert select_boundary_field("PRES", "tropopause") is True


def test_tropopause_temperature():
    assert select_boundary_field("TMP", "tropopause") is True


def test_surface_wind():
    assert select_boundary_field("UGRD", "10 m above ground") is True


def test_invalid_boundary():
    assert select_boundary_field("TMP", "850 mb") is False






##remove rh
def test_excluded_pressure_humidity():
    assert select_pressure_field("RH", "850 mb") is False


def test_excluded_boundary_humidity():
    assert select_boundary_field("RH", "2 m above ground") is False