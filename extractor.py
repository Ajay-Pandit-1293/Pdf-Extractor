import re

# ─────────────────────────────────────────────
# NOTE: Use pdfplumber instead of PyPDF2
# Install: pip install pdfplumber
# PyPDF2 garbles the unicode subscript digits
# ─────────────────────────────────────────────

try:
    import pdfplumber
except ImportError:
    raise ImportError("Run: pip install pdfplumber")


def normalize_price(s):
    """
    The PDF uses Unicode subscript digits for some numbers
    e.g.  £4₉.₉5  →  £49.95
    This map fixes them before float conversion.
    """
    subscript_map = str.maketrans('₀₁₂₃₄₅₆₇₈₉', '0123456789')
    return s.translate(subscript_map)


def extract_text_from_pdf(filepath):
    """Extract and concatenate text from all pages using pdfplumber."""
    pages_text = []
    with pdfplumber.open(filepath) as pdf:
        for page in pdf.pages:
            t = page.extract_text()
            if t:
                pages_text.append(t)
    return "\n".join(pages_text)


def extract_text_from_txt(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        return f.read()


def parse_purchase_order(text):
    """
    Parse a Seasalt-style Purchase Order PDF.

    Returns a list of dicts — one per LOT row (size-level detail).
    Also attaches header fields (PO number, buyer, product etc.) to each row.
    """

    # ── Header fields ──────────────────────────────────────────────────────
    po_number_m  = re.search(r"Number\s+(PO-[\w]+)",            text)
    po_date_m    = re.search(r"Date\s+(\d{2}/\d{2}/\d{4})",    text)
    buyer_m      = re.search(r"Buyer\s+([A-Za-z ]+)",           text)
    delivery_m   = re.search(r"Delivery terms\s+([^\n]+)",      text)
    item_m       = re.search(r"(B-[A-Z0-9\-]+)\s+(.+?)\s+\d{10}", text)

    po_number    = po_number_m.group(1).strip()  if po_number_m  else "N/A"
    po_date      = po_date_m.group(1).strip()    if po_date_m    else "N/A"
    buyer_name   = buyer_m.group(1).strip()      if buyer_m      else "N/A"
    del_terms    = delivery_m.group(1).strip()   if delivery_m   else "N/A"
    product_name = item_m.group(2).strip()       if item_m       else "N/A"
    item_number  = item_m.group(1).strip()       if item_m       else "N/A"
    supplier     = "Brij Designs"
    buyer_co     = "Seasalt Limited"

    orders = []

    # ── Page 1 – Summary table (RRP-level, one row per UK size) ───────────
    # Format: UK XX  US XX  EU XX  £4₉.₉5  5056831806378  168
    summary_pattern = re.findall(
        r"(UK[\s\d\-]+?)\s+(US[\s\d\-]+?)\s+(EU[\s\d\-]+?)\s+"
        r"(£[\d\u2080-\u2089.]+)\s+(\d{13})\s+(\d+)",
        text
    )
    for row in summary_pattern:
        uk_size, us_size, eu_size, raw_rrp, barcode, qty = row
        rrp = float(normalize_price(raw_rrp.replace('£', '')))
        orders.append({
            "record_type": "SUMMARY",
            "po_number":   po_number,
            "po_date":     po_date,
            "buyer":       buyer_co,
            "buyer_name":  buyer_name,
            "supplier":    supplier,
            "product":     product_name,
            "item_number": item_number,
            "lot_id":      "",
            "uk_size":     uk_size.strip(),
            "us_size":     us_size.strip(),
            "eu_size":     eu_size.strip(),
            "barcode":     barcode.strip(),
            "quantity":    int(qty),
            "unit_price":  rrp,
            "line_total":  round(rrp * int(qty), 2),
            "stock_status": "SUMMARY",
            "delivery_terms": del_terms,
        })

    # ── Pages 2-4 – LOT detail rows (per-lot, per-size breakdown) ─────────
    # Format: LOT-635089271  UK 10  53  GBP  £7.15  £378.₉5
    lot_pattern = re.findall(
        r"(LOT-\d+)\s+(UK[\s\d\-]+?)\s+(\d+)\s+GBP\s+"
        r"(£[\d\u2080-\u2089.]+)\s+(£[\d\u2080-\u2089.,]+)",
        text
    )

    # Also extract stock statuses in order they appear (one per page 2-4)
    stock_statuses = re.findall(
        r"Stock Status.*?\n.*?(NOPK-LNCH|Retail|Wholesale)",
        text
    )

    # Map LOT IDs to stock status by range (LOT IDs are sequential per page)
    # Pages: 2=NOPK-LNCH (LOTs ..271-275), 3=Retail (..261-270), 4=Wholesale (..276-285)
    for row in lot_pattern:
        lot_id, uk_size, qty, raw_unit, raw_total = row
        unit  = float(normalize_price(raw_unit.replace('£', '')))
        total = float(normalize_price(raw_total.replace('£', '').replace(',', '')))

        # Determine stock status from LOT ID range
        lot_num = int(lot_id.split('-')[1])
        if 635089271 <= lot_num <= 635089275:
            status = "NOPK-LNCH"
        elif 635089261 <= lot_num <= 635089270:
            status = "Retail"
        elif 635089276 <= lot_num <= 635089285:
            status = "Wholesale"
        else:
            status = "Unknown"

        orders.append({
            "record_type":  "LOT",
            "po_number":    po_number,
            "po_date":      po_date,
            "buyer":        buyer_co,
            "buyer_name":   buyer_name,
            "supplier":     supplier,
            "product":      product_name,
            "item_number":  item_number,
            "lot_id":       lot_id,
            "uk_size":      uk_size.strip(),
            "us_size":      "",
            "eu_size":      "",
            "barcode":      "",
            "quantity":     int(qty),
            "unit_price":   unit,
            "line_total":   total,
            "stock_status": status,
            "delivery_terms": del_terms,
        })

    return orders