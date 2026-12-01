-- VyapaarVoice SQLite Database Schema
PRAGMA foreign_keys = ON;

-- 1. Customers Table (Khata / Ledger)
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    kannada_name TEXT,
    phone TEXT,
    address TEXT,
    current_balance REAL NOT NULL DEFAULT 0.0, -- Positive: customer owes shop (udhari), Negative: advance credit
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Inventory Items Table
CREATE TABLE IF NOT EXISTS inventory_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    kannada_name TEXT,
    category TEXT NOT NULL DEFAULT 'General',
    aliases TEXT, -- comma-separated Kanglish/Hindi/colloquial aliases (e.g. "haalu,paal,doodh")
    purchase_price REAL NOT NULL DEFAULT 0.0,
    unit_price REAL NOT NULL, -- Selling price
    stock_qty REAL NOT NULL DEFAULT 0.0,
    unit TEXT NOT NULL DEFAULT 'kg', -- 'kg', 'packet', 'litre', 'piece'
    min_stock_alert REAL NOT NULL DEFAULT 5.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Transactions Table (All financial movements)
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tx_type TEXT NOT NULL CHECK(tx_type IN ('SALE', 'EXPENSE', 'CREDIT_GIVEN', 'CREDIT_REPAID', 'REPAYMENT')),
    customer_id INTEGER,
    total_amount REAL NOT NULL CHECK(total_amount > 0),
    amount_paise INTEGER NOT NULL DEFAULT 0,
    description TEXT,
    raw_voice_input TEXT,
    language TEXT DEFAULT 'kn-IN',
    status TEXT NOT NULL DEFAULT 'CONFIRMED' CHECK(status IN ('CONFIRMED', 'CANCELLED')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE SET NULL
);

-- 4. Transaction Items Table (Line items for sales or stock updates)
CREATE TABLE IF NOT EXISTS transaction_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_id INTEGER NOT NULL,
    item_id INTEGER,
    item_name TEXT NOT NULL,
    quantity REAL NOT NULL DEFAULT 1.0,
    unit_price REAL NOT NULL DEFAULT 0.0,
    subtotal REAL NOT NULL DEFAULT 0.0,
    FOREIGN KEY (transaction_id) REFERENCES transactions(id) ON DELETE CASCADE,
    FOREIGN KEY (item_id) REFERENCES inventory_items(id) ON DELETE SET NULL
);

-- 5. Audit Log (History of voice actions & confirmations)
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    action TEXT NOT NULL,
    details TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 6. Stock Movements Table (Inventory Stock In / Stock Out history)
CREATE TABLE IF NOT EXISTS stock_movements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL,
    movement_type TEXT NOT NULL CHECK(movement_type IN ('IN', 'OUT', 'ADJUSTMENT')),
    quantity REAL NOT NULL CHECK(quantity > 0),
    previous_stock REAL NOT NULL DEFAULT 0.0,
    new_stock REAL NOT NULL DEFAULT 0.0,
    unit_cost REAL DEFAULT 0.0,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (item_id) REFERENCES inventory_items(id) ON DELETE CASCADE
);

-- 7. Shop Settings & Preferences Table
CREATE TABLE IF NOT EXISTS shop_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
