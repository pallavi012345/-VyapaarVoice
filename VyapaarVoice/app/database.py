import os
import sqlite3
import logging

logger = logging.getLogger(__name__)

DEFAULT_DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data')
DEFAULT_DB_PATH = os.path.join(DEFAULT_DB_DIR, 'vyapaarvoice.db')


def get_db_path():
    """Returns the absolute path to the SQLite database file."""
    path = os.environ.get('DATABASE_PATH', DEFAULT_DB_PATH)
    directory = os.path.dirname(path)
    if directory and not os.path.exists(directory):
        os.makedirs(directory, exist_ok=True)
    return path


def get_db():
    """Returns a SQLite connection with Row factory enabled."""
    db_path = get_db_path()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(seed=True):
    """Initializes tables using schema.sql and populates initial seed data if empty."""
    db_path = get_db_path()
    schema_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schema.sql')

    logger.info("Initializing database at: %s", db_path)

    with open(schema_path, 'r', encoding='utf-8') as f:
        schema_sql = f.read()

    with get_db() as conn:
        conn.executescript(schema_sql)

        # Run safe migrations
        migrate_schema(conn)

        if seed:
            seed_initial_data(conn)
        conn.commit()
    logger.info("Database initialized successfully.")


def migrate_schema(conn):
    """Safely adds missing columns and tables to existing databases without data loss."""
    cursor = conn.cursor()

    # 1. Check transactions table columns
    cursor.execute("PRAGMA table_info(transactions)")
    tx_columns = [row[1] for row in cursor.fetchall()]

    if 'amount_paise' not in tx_columns:
        logger.info("Migrating: adding amount_paise column to transactions table...")
        cursor.execute("ALTER TABLE transactions ADD COLUMN amount_paise INTEGER NOT NULL DEFAULT 0")

    # 2. Check inventory_items table columns
    cursor.execute("PRAGMA table_info(inventory_items)")
    inv_columns = [row[1] for row in cursor.fetchall()]

    if 'category' not in inv_columns:
        logger.info("Migrating: adding category column to inventory_items table...")
        cursor.execute("ALTER TABLE inventory_items ADD COLUMN category TEXT NOT NULL DEFAULT 'General'")

    if 'purchase_price' not in inv_columns:
        logger.info("Migrating: adding purchase_price column to inventory_items table...")
        cursor.execute("ALTER TABLE inventory_items ADD COLUMN purchase_price REAL NOT NULL DEFAULT 0.0")

    # 3. Create stock_movements table if not exists
    cursor.execute("""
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
        )
    """)

    # 4. Create shop_settings table if not exists
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS shop_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()


def seed_initial_data(conn):
    """Seeds typical Karnataka kirana store items, customers and shop settings for Shree Lakshmi Provision Store."""
    cursor = conn.cursor()

    # Check customers
    cursor.execute("SELECT COUNT(*) FROM customers")
    cust_count = cursor.fetchone()[0]

    if cust_count == 0:
        logger.info("Seeding initial customers for Shree Lakshmi Provision Store...")
        # Ramesh Kumar starts with 0.0 balance so transactions (+500 credit, -200 repayment) = 300.0 balance
        initial_customers = [
            ("Ramesh Kumar", "ರಮೇಶ್ ಕುಮಾರ್", "9845012345", "Gandhi Bazaar, Shop #12", 0.0),
            ("Suresh Gowda", "ಸುರೇಶ್ ಗೌಡ", "9845098765", "Main Road, Cross 3", 0.0),
            ("Manjunath", "ಮಂಜುನಾಥ್", "9740112233", "Temple Street", 120.0),
            ("Lakshmi Amma", "ಲಕ್ಷ್ಮಿ ಅಮ್ಮ", "9900223344", "Behind Govt School", 0.0),
            ("Anand", "ಆನಂದ್", "9886334455", "Market Yard", 500.0)
        ]
        cursor.executemany(
            """INSERT INTO customers (name, kannada_name, phone, address, current_balance)
               VALUES (?, ?, ?, ?, ?)""",
            initial_customers
        )

    # Check inventory
    cursor.execute("SELECT COUNT(*) FROM inventory_items")
    item_count = cursor.fetchone()[0]

    if item_count == 0:
        logger.info("Seeding initial inventory items...")
        initial_items = [
            ("Sona Masoori Rice", "ಅಕ್ಕಿ", "Grains", "rice,akki,chawal,sona masoori", 48.0, 60.0, 50.0, "kg", 15.0),
            ("Sugar", "ಸಕ್ಕರೆ", "Essentials", "sugar,sakkare,cheeni", 38.0, 45.0, 30.0, "kg", 10.0),
            ("Wheat Flour (Atta)", "ಗೋಧಿ ಹಿಟ್ಟು", "Flour", "wheat,godhi,atta,flour", 32.0, 40.0, 40.0, "kg", 10.0),
            ("Cooking Oil", "ಅಡುಗೆ ಎಣ್ಣೆ", "Oils", "oil,enne,aduge enne,tel", 115.0, 135.0, 20.0, "litre", 8.0),
            ("Tea Powder", "ಚಹಾ ಪುಡಿ", "Beverages", "tea,chaha,chai,tea powder,chaha pudi", 90.0, 110.0, 15.0, "packet", 5.0),
            ("Nandini Milk", "ನಂದಿನಿ ಹಾಲು", "Dairy", "milk,haalu,haalu packet,doodh,nandini", 21.0, 24.0, 40.0, "packet", 10.0),
            ("Toor Dal", "ತೊಗರಿ ಬೇಳೆ", "Pulses", "dal,bele,thogari bele,toor dal,arhar", 140.0, 160.0, 25.0, "kg", 5.0),
            ("Marie Biscuit", "ಬಿಸ್ಕತ್ತು", "Snacks", "biscuit,biskettu,parle,marie", 8.0, 10.0, 60.0, "packet", 15.0),
            ("Lifebuoy Soap", "ಸೋಪು", "Personal Care", "soap,sopu,sabun", 28.0, 35.0, 35.0, "piece", 8.0)
        ]
        cursor.executemany(
            """INSERT INTO inventory_items (name, kannada_name, category, aliases, purchase_price, unit_price, stock_qty, unit, min_stock_alert)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            initial_items
        )

        # Seed initial stock movements for these items
        cursor.execute("SELECT id, stock_qty, purchase_price FROM inventory_items")
        for item_id, qty, cost in cursor.fetchall():
            cursor.execute("""
                INSERT INTO stock_movements (item_id, movement_type, quantity, previous_stock, new_stock, unit_cost, notes)
                VALUES (?, 'IN', ?, 0.0, ?, ?, 'Initial inventory stock opening')
            """, (item_id, qty, qty, cost))

    # Check transactions
    cursor.execute("SELECT COUNT(*) FROM transactions")
    tx_count = cursor.fetchone()[0]

    if tx_count == 0:
        logger.info("Seeding initial sample transactions for Shree Lakshmi Provision Store...")
        cursor.execute(
            """INSERT INTO transactions (tx_type, total_amount, amount_paise, description, raw_voice_input, status)
               VALUES ('SALE', 120.0, 12000, '2kg Sona Masoori Rice cash sale', '2 kg akki sale aaythu', 'CONFIRMED')"""
        )
        cursor.execute(
            """INSERT INTO transactions (tx_type, total_amount, amount_paise, description, raw_voice_input, status)
               VALUES ('EXPENSE', 40.0, 4000, 'Tea and snacks for shop', 'Chaha kharchu 40 rupayi', 'CONFIRMED')"""
        )

    # Check shop settings
    cursor.execute("SELECT COUNT(*) FROM shop_settings")
    settings_count = cursor.fetchone()[0]

    if settings_count == 0:
        logger.info("Seeding default shop settings...")
        default_settings = [
            ("shop_name", "Shree Lakshmi Provision Store"),
            ("owner_name", "Mithun Chawan"),
            ("phone", "9845012345"),
            ("address", "Gandhi Bazaar, Mysuru, Karnataka"),
            ("language", "kn-IN"),
            ("voice_enabled", "true"),
            ("voice_rate", "1.0"),
            ("voice_pitch", "1.0")
        ]
        cursor.executemany(
            "INSERT OR REPLACE INTO shop_settings (key, value) VALUES (?, ?)",
            default_settings
        )
