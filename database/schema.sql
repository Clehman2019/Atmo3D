BEGIN;

-- Shared geographic coordinates
CREATE TABLE grid (
    grid_id INTEGER PRIMARY KEY,
    nx INTEGER NOT NULL,
    ny INTEGER NOT NULL,
    latitude BYTEA NOT NULL,
    longitude BYTEA NOT NULL
);

-- Pressure-level atmospheric data
CREATE TABLE pressure_data (
    step SMALLINT NOT NULL,
    pressure_hpa SMALLINT NOT NULL,
    temperature BYTEA NOT NULL,
    height BYTEA NOT NULL,
    u BYTEA NOT NULL,
    v BYTEA NOT NULL,
    wz BYTEA NOT NULL, 

    PRIMARY KEY (step, pressure_hpa),

    CHECK (step BETWEEN 0 AND 48 AND step % 3 = 0),
    CHECK (pressure_hpa BETWEEN 100 AND 1000
           AND pressure_hpa % 25 = 0)
);

-- Surface data
CREATE TABLE surface_data (
    step SMALLINT PRIMARY KEY,
    surface_pressure BYTEA NOT NULL,
    terrain_height BYTEA NOT NULL,

    CHECK (step BETWEEN 0 AND 48 AND step % 3 = 0)
);

-- 2-meter temperature
CREATE TABLE data_2m (
    step SMALLINT PRIMARY KEY,
    temperature BYTEA NOT NULL,

    CHECK (step BETWEEN 0 AND 48 AND step % 3 = 0)
);

-- 10-meter wind
CREATE TABLE data_10m (
    step SMALLINT PRIMARY KEY,
    u BYTEA NOT NULL,
    v BYTEA NOT NULL,

    CHECK (step BETWEEN 0 AND 48 AND step % 3 = 0)
);

-- Tropopause data
CREATE TABLE tropopause_data (
    step SMALLINT PRIMARY KEY,
    pressure BYTEA NOT NULL,
    height BYTEA NOT NULL,
    temperature BYTEA NOT NULL,
    u BYTEA NOT NULL,
    v BYTEA NOT NULL,

    CHECK (step BETWEEN 0 AND 48 AND step % 3 = 0)
);

COMMIT;