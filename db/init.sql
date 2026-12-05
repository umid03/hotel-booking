CREATE TABLE IF NOT EXISTS rooms (
    room_number TEXT PRIMARY KEY,
    room_type TEXT NOT NULL
);

INSERT INTO rooms (room_number, room_type)
VALUES ('R7', 'Standard'), ('R8', 'Deluxe')
ON CONFLICT (room_number) DO NOTHING;

CREATE TABLE IF NOT EXISTS reservations (
    id TEXT PRIMARY KEY,
    guest_name TEXT NOT NULL,
    guest_email TEXT NOT NULL,
    room_number TEXT NOT NULL REFERENCES rooms (room_number),
    check_in DATE NOT NULL,
    check_out DATE NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('Confirmed', 'Cancelled')),
    CHECK (check_out > check_in)
);

CREATE EXTENSION IF NOT EXISTS btree_gist;

DO $$
BEGIN
    ALTER TABLE reservations DROP CONSTRAINT IF EXISTS reservations_no_overlap;
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'reservations'::regclass
          AND conname = 'reservations_no_overlap'
    ) THEN
        ALTER TABLE reservations
            ADD CONSTRAINT reservations_no_overlap
            EXCLUDE USING gist (
                room_number WITH =,
                daterange(check_in, check_out, '[)') WITH &&
            )
            WHERE (status IN ('Pending', 'Confirmed'));
    END IF;
END
$$;

CREATE SEQUENCE IF NOT EXISTS reservation_id_seq START WITH 101;

SELECT setval(
    'reservation_id_seq',
    GREATEST(
        COALESCE(
            (SELECT MAX(substring(id FROM 2)::bigint)
             FROM reservations
             WHERE id ~ '^R[0-9]+$'),
            100
        ),
        100
    ),
    true
);

CREATE INDEX IF NOT EXISTS reservations_room_dates_status_idx
    ON reservations (room_number, status, check_in, check_out);

CREATE TABLE IF NOT EXISTS idempotency_keys (
    key TEXT PRIMARY KEY,
    request_hash TEXT NOT NULL,
    reservation_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

SELECT pg_create_physical_replication_slot('replica');

ALTER TABLE rooms ADD COLUMN IF NOT EXISTS in_service BOOLEAN NOT NULL DEFAULT true;

ALTER TABLE reservations ADD COLUMN IF NOT EXISTS special_request TEXT;
ALTER TABLE reservations ADD COLUMN IF NOT EXISTS version JSONB NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE reservations DROP CONSTRAINT IF EXISTS reservations_special_request_check;
ALTER TABLE reservations ADD CONSTRAINT reservations_special_request_check
    CHECK (special_request IS NULL OR char_length(special_request) BETWEEN 1 AND 200);

CREATE TABLE IF NOT EXISTS clashes (
    reservation_id TEXT NOT NULL,
    rival_id TEXT NOT NULL,
    special_request TEXT NOT NULL,
    UNIQUE NULLS NOT DISTINCT (reservation_id, rival_id, special_request)
);

ALTER TABLE reservations DROP CONSTRAINT IF EXISTS reservations_status_check;
ALTER TABLE reservations ADD CONSTRAINT reservations_status_check
    CHECK (status IN ('Pending', 'Confirmed', 'Cancelled'));

CREATE TABLE IF NOT EXISTS outbox (
    id BIGINT GENERATED ALWAYS AS IDENTITY (START WITH 9001),
    reservation_id TEXT NOT NULL,
    event TEXT NOT NULL,
    payload JSONB NOT NULL,
    sent BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (reservation_id, event)
);

CREATE TABLE IF NOT EXISTS saga_runs (
    reservation_id TEXT PRIMARY KEY,
    state TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS emails (
    note_id BIGINT PRIMARY KEY,
    reservation_id TEXT NOT NULL,
    guest_email TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS decisions (
    reservation_id TEXT PRIMARY KEY,
    decision TEXT NOT NULL CHECK (decision IN ('commit', 'abort')),
    decided_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
