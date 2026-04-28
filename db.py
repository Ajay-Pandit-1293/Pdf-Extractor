import mysql.connector

# ─── Change these to match your MySQL setup ───────────────────────────────
DB_CONFIG = {
    "host":     "localhost",
    "user":     "root",
    "password": "This is not password",   # ← PUT YOUR PASSWORD HERE
    "database": "company_orders"
}
# ─────────────────────────────────────────────────────────────────────────


def get_connection():
    return mysql.connector.connect(**DB_CONFIG)


def create_table():
    """Auto-creates the table on first run."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS purchase_orders (
            id            INT AUTO_INCREMENT PRIMARY KEY,
            record_type   VARCHAR(20),
            po_number     VARCHAR(50),
            po_date       VARCHAR(20),
            buyer         VARCHAR(200),
            buyer_name    VARCHAR(200),
            supplier      VARCHAR(200),
            product       VARCHAR(300),
            item_number   VARCHAR(100),
            lot_id        VARCHAR(50),
            uk_size       VARCHAR(20),
            us_size       VARCHAR(20),
            eu_size       VARCHAR(20),
            barcode       VARCHAR(20),
            quantity      INT,
            unit_price    DECIMAL(10,2),
            line_total    DECIMAL(10,2),
            stock_status  VARCHAR(50),
            delivery_terms VARCHAR(100),
            source_file   VARCHAR(200),
            created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    cursor.close()
    conn.close()


def insert_order(o, source_file):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO purchase_orders
        (record_type, po_number, po_date, buyer, buyer_name, supplier,
         product, item_number, lot_id, uk_size, us_size, eu_size,
         barcode, quantity, unit_price, line_total, stock_status,
         delivery_terms, source_file)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, (
        o["record_type"], o["po_number"], o["po_date"],
        o["buyer"], o["buyer_name"], o["supplier"],
        o["product"], o["item_number"], o["lot_id"],
        o["uk_size"], o["us_size"], o["eu_size"],
        o["barcode"], o["quantity"], o["unit_price"],
        o["line_total"], o["stock_status"], o["delivery_terms"],
        source_file
    ))
    conn.commit()
    cursor.close()
    conn.close()


def get_all_orders():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM purchase_orders ORDER BY po_number, record_type, uk_size")
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return rows