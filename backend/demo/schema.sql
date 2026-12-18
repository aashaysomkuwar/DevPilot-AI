CREATE TABLE receipts (
    order_id TEXT PRIMARY KEY,
    amount INTEGER NOT NULL CHECK (amount >= 0),
    currency VARCHAR(3) NOT NULL
);
