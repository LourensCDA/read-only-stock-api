-- Stock items for the made-up workshop. cost_price_cents and supplier_note are internal:
-- the API never returns them.
CREATE TABLE item (
    code             TEXT    PRIMARY KEY CHECK (code GLOB 'STK-[0-9][0-9][0-9][0-9]'),
    name             TEXT    NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
    category         TEXT    NOT NULL CHECK (category IN ('electrical', 'finishing', 'fixings', 'safety', 'timber')),
    unit             TEXT    NOT NULL CHECK (length(unit) BETWEEN 1 AND 20),
    quantity         INTEGER NOT NULL CHECK (quantity >= 0),
    reorder_level    INTEGER NOT NULL CHECK (reorder_level >= 0),
    cost_price_cents INTEGER NOT NULL CHECK (cost_price_cents >= 0),
    supplier_note    TEXT    NOT NULL DEFAULT ''
) WITHOUT ROWID;
