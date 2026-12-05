CREATE TABLE accounts (
    guest_email TEXT PRIMARY KEY,
    balance NUMERIC(10,2) NOT NULL,
    closed BOOLEAN NOT NULL DEFAULT false
);

CREATE TABLE charges (
    charge_id TEXT PRIMARY KEY,
    reservation_id TEXT NOT NULL,
    guest_email TEXT NOT NULL,
    amount NUMERIC(10,2) NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('charged','refunded','declined'))
);

CREATE TABLE payments (
    reservation_id TEXT PRIMARY KEY,
    guest_email TEXT NOT NULL REFERENCES accounts (guest_email),
    amount NUMERIC(10,2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO accounts (guest_email, balance) VALUES
    ('maya@example.com', 500.00),
    ('omar@example.com', 500.00),
    ('nora@example.com', 500.00),
    ('ali@example.com', 100.00);
