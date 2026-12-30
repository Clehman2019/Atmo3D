BEGIN;

DO $$
DECLARE
    -- Placeholder binary data for testing database constraints
    sample BYTEA := decode('00000000', 'hex');

BEGIN

    -- Test valid grid insertion
    INSERT INTO grid
    VALUES (1, 1799, 1059, sample, sample);

    RAISE NOTICE 'PASS: Valid grid';


    -- Test valid pressure-level data
    INSERT INTO pressure_data
    VALUES (6, 850, sample, sample, sample, sample, sample);

    RAISE NOTICE 'PASS: Valid pressure data';


    -- Test invalid forecast step
    BEGIN
        INSERT INTO pressure_data
        VALUES (5, 850, sample, sample, sample, sample, sample);

        RAISE EXCEPTION 'FAIL: Invalid forecast step accepted';

    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: Invalid forecast step rejected';
    END;


    -- Test forecast step outside allowed range
    BEGIN
        INSERT INTO pressure_data
        VALUES (51, 850, sample, sample, sample, sample, sample);

        RAISE EXCEPTION 'FAIL: Out-of-range forecast step accepted';

    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: Out-of-range forecast step rejected';
    END;


    -- Test invalid pressure level
    BEGIN
        INSERT INTO pressure_data
        VALUES (6, 851, sample, sample, sample, sample, sample);

        RAISE EXCEPTION 'FAIL: Invalid pressure level accepted';

    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: Invalid pressure level rejected';
    END;


    -- Test pressure level outside allowed range
    BEGIN
        INSERT INTO pressure_data
        VALUES (6, 50, sample, sample, sample, sample, sample);

        RAISE EXCEPTION 'FAIL: Out-of-range pressure level accepted';

    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: Out-of-range pressure level rejected';
    END;


    -- Test duplicate pressure data
    BEGIN
        INSERT INTO pressure_data
        VALUES (6, 850, sample, sample, sample, sample, sample);

        RAISE EXCEPTION 'FAIL: Duplicate pressure data accepted';

    EXCEPTION
        WHEN unique_violation THEN
            RAISE NOTICE 'PASS: Duplicate pressure data rejected';
    END;


    -- Test missing required variable
    BEGIN
        INSERT INTO pressure_data
        VALUES (9, 850, NULL, sample, sample, sample, sample);

        RAISE EXCEPTION 'FAIL: Missing temperature accepted';

    EXCEPTION
        WHEN not_null_violation THEN
            RAISE NOTICE 'PASS: Missing temperature rejected';
    END;


    -- Test valid surface data
    INSERT INTO surface_data
    VALUES (6, sample, sample);

    RAISE NOTICE 'PASS: Valid surface data';


    -- Test invalid surface data
    BEGIN
        INSERT INTO surface_data
        VALUES (5, sample, sample);

        RAISE EXCEPTION 'FAIL: Invalid surface step accepted';

    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: Invalid surface step rejected';
    END;


    -- Test valid 2-meter data
    INSERT INTO data_2m
    VALUES (6, sample);

    RAISE NOTICE 'PASS: Valid 2-meter data';


    -- Test invalid 2-meter data
    BEGIN
        INSERT INTO data_2m
        VALUES (5, sample);

        RAISE EXCEPTION 'FAIL: Invalid 2-meter step accepted';

    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: Invalid 2-meter step rejected';
    END;


    -- Test valid 10-meter data
    INSERT INTO data_10m
    VALUES (6, sample, sample);

    RAISE NOTICE 'PASS: Valid 10-meter data';


    -- Test invalid 10-meter data
    BEGIN
        INSERT INTO data_10m
        VALUES (5, sample, sample);

        RAISE EXCEPTION 'FAIL: Invalid 10-meter step accepted';

    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: Invalid 10-meter step rejected';
    END;


    -- Test valid tropopause data
    INSERT INTO tropopause_data
    VALUES (6, sample, sample, sample, sample, sample);

    RAISE NOTICE 'PASS: Valid tropopause data';


    -- Test invalid tropopause data
    BEGIN
        INSERT INTO tropopause_data
        VALUES (5, sample, sample, sample, sample, sample);

        RAISE EXCEPTION 'FAIL: Invalid tropopause step accepted';

    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: Invalid tropopause step rejected';
    END;


    RAISE NOTICE 'All 16 schema tests passed';

END;
$$;

-- Remove all temporary test records
ROLLBACK;