CREATE TABLE IF NOT EXISTS sales (
    sale_id SERIAL PRIMARY KEY,
    region VARCHAR(100) NOT NULL,
    product VARCHAR(100) NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    sale_date DATE NOT NULL
);

INSERT INTO sales (region, product, amount, sale_date)
VALUES
    ('South', 'Laptop', 75000, '2026-10-05'),
    ('South', 'Mobile', 25000, '2026-10-12'),
    ('North', 'Laptop', 80000, '2026-10-08'),
    ('North', 'Tablet', 30000, '2026-10-15'),
    ('West', 'Mobile', 22000, '2026-10-10'),
    ('West', 'Laptop', 70000, '2026-10-20'),
    ('East', 'Tablet', 28000, '2026-10-18'),
    ('East', 'Mobile', 24000, '2026-10-25');