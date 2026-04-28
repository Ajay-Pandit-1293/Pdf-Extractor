from flask import Flask, request, redirect, url_for, render_template
from tabulate import tabulate
import os
from db import insert_order, get_all_orders, get_connection, create_table

from db import insert_order, get_all_orders, create_table
from extractor import extract_text_from_pdf, extract_text_from_txt, parse_purchase_order

app = Flask(__name__)
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Auto-create DB table when app starts
create_table()


@app.route("/")
def index():
    orders = get_all_orders()
    return render_template("index.html", orders=orders)


@app.route("/upload", methods=["POST"])
def upload():
    file = request.files.get("file")
    if not file or file.filename == "":
        return "❌ No file selected.", 400

    filepath = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(filepath)

    # Extract text
    if file.filename.lower().endswith(".pdf"):
        text = extract_text_from_pdf(filepath)
    elif file.filename.lower().endswith(".txt"):
        text = extract_text_from_txt(filepath)
    else:
        return "❌ Only PDF or TXT files are supported.", 400

    # Parse
    orders = parse_purchase_order(text)

    if not orders:
        return "⚠️ No data could be extracted from this file. Check the PDF format.", 400

    # Save to DB
    for o in orders:
        insert_order(o, file.filename)

    # ── Print to PyCharm console in grid table ──────────────────────────
    summary = [o for o in orders if o["record_type"] == "SUMMARY"]
    lots    = [o for o in orders if o["record_type"] == "LOT"]

    print(f"\n{'='*70}")
    print(f"  ✅  FILE: {file.filename}  |  PO: {orders[0]['po_number']}  |  Date: {orders[0]['po_date']}")
    print(f"  Buyer: {orders[0]['buyer']}  |  Supplier: {orders[0]['supplier']}")
    print(f"  Product: {orders[0]['product']}  |  Item: {orders[0]['item_number']}")
    print(f"{'='*70}")

    if summary:
        print("\n📋 SUMMARY TABLE (Page 1 — RRP per size):")
        print(tabulate(
            [(o["uk_size"], o["us_size"], o["eu_size"],
              o["barcode"], f"£{o['unit_price']}", o["quantity"],
              f"£{o['line_total']}") for o in summary],
            headers=["UK Size", "US Size", "EU Size", "Barcode", "RRP", "Qty", "Total"],
            tablefmt="grid"
        ))

    if lots:
        print("\n📦 LOT DETAIL ROWS (Pages 2-4 — per stock category):")
        print(tabulate(
            [(o["lot_id"], o["uk_size"], o["stock_status"],
              o["quantity"], f"£{o['unit_price']}", f"£{o['line_total']}") for o in lots],
            headers=["LOT ID", "UK Size", "Stock Status", "Qty", "Unit Price", "Line Total"],
            tablefmt="grid"
        ))

    total_qty = sum(o["quantity"] for o in summary)
    print(f"\n  TOTAL QUANTITY: {total_qty} units")
    print(f"  TOTAL ROWS SAVED TO DB: {len(orders)}\n")

    return redirect(url_for("index"))


@app.route("/console")
def show_console():
    """View all DB records as a table in browser AND PyCharm console."""
    orders = get_all_orders()
    if not orders:
        return "<h3>No records in database yet.</h3>"

    rows = [(o["po_number"], o["record_type"], o["product"][:30],
             o["uk_size"], o["stock_status"], o["quantity"],
             f"£{o['unit_price']}", f"£{o['line_total']}") for o in orders]

    table = tabulate(
        rows,
        headers=["PO No", "Type", "Product", "UK Size", "Status", "Qty", "Unit £", "Total £"],
        tablefmt="grid"
    )
    print("\n📋 ALL DATABASE RECORDS:")
    print(table)
    return f"<pre style='font-size:13px;padding:20px'>{table}</pre>"

@app.route("/delete/<int:order_id>", methods=["POST"])
def delete_order(order_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM purchase_orders WHERE id = %s", (order_id,))
    conn.commit()
    cursor.close()
    conn.close()
    print(f"🗑️ Deleted record ID: {order_id}")
    return redirect(url_for("index"))

@app.route("/delete_all", methods=["POST"])
def delete_all():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM purchase_orders")
    conn.commit()
    cursor.close()
    conn.close()
    print("🗑️ All records deleted from database.")
    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(debug=True)