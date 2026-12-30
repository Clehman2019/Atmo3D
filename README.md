## Atmospheric Data Structure

### Pressure-Level Dataset in Xarray FORMAT
The RRFS pressure-level dataset contains five variables
- 37 vertical pressure levels ranging from 100 to 1000mb (25mb intervals)
- 1799latx1059lon

Each variable is represented as a three-dimensional Float32 array with dimensions `(pressure, y, x)`

| Variable | Description | Dimensions | Units |
|---|---|---|---|
| `t` | Temperature | (37, 1059, 1799) | K |
| `gh` | Geopotential height | (37, 1059, 1799) | gpm |
| `u` | U wind component | (37, 1059, 1799) | m/s |
| `v` | V wind component | (37, 1059, 1799) | m/s |
| `wz` | Geometric vertical velocity | (37, 1059, 1799) | m/s |

All variables share the same geographic coordinates, pressure levels,
model initialization time, forecast step, and valid time.

The original spatial resolution, numerical precision, and
below-ground values are preserved during ingestion.


## PostgreSQL Schema
### Pressure Data
| step | pressure_hpa | temperature | height | u | v | wz |
|---:|---:|---|---|---|---|---|
| 0 | 1000 | BYTEA | BYTEA | BYTEA | BYTEA | BYTEA |
| 0 | 975 | BYTEA | BYTEA | BYTEA | BYTEA | BYTEA |
| 3 | 1000 | BYTEA | BYTEA | BYTEA | BYTEA | BYTEA |
### Surface Data
| step | surface_pressure | terrain_height |
|---:|---|---|
| 0 | BYTEA | BYTEA |
| 3 | BYTEA | BYTEA |
### 2m Data
| step | temperature |
|---:|---|
| 0 | BYTEA |
| 3 | BYTEA |
### 10m Data
| step | u | v |
|---:|---|---|
| 0 | BYTEA | BYTEA |
| 3 | BYTEA | BYTEA |
### Tropopause Data
| step | pressure | height | temperature | u | v |
|---:|---|---|---|---|---|
| 0 | BYTEA | BYTEA | BYTEA | BYTEA | BYTEA |
| 3 | BYTEA | BYTEA | BYTEA | BYTEA | BYTEA |
### Geographic Grid
| grid_id | nx | ny | latitude | longitude |
|---:|---:|---:|---|---|
| 1 | 1799 | 1059 | BYTEA | BYTEA |

Each atmospheric BYTEA cell contains a complete 1059 × 1799
Float32 array stored in row-major order without loss of precision.