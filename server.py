from flask import Flask, request, jsonify
import sqlite3
import os
import json
import requests
folder = os.path.dirname(os.path.abspath(__file__))
db_file = os.path.join(folder, "store.db")

app = Flask(__name__)


def db():
    con = sqlite3.connect(db_file)
    con.row_factory = sqlite3.Row
    return con


# 1. create the table if it does not exist
con = db()
con.execute(
    "CREATE TABLE IF NOT EXISTS products ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "name TEXT, price REAL, stock INTEGER, image TEXT)"
)
con.commit()
con.close()

# 2. add the new columns to an existing table (old rows are kept)
con = db()
cols = [c["name"] for c in con.execute("PRAGMA table_info(products)").fetchall()]
if "category" not in cols:
    con.execute("ALTER TABLE products ADD COLUMN category TEXT DEFAULT ''")
if "brand" not in cols:
    con.execute("ALTER TABLE products ADD COLUMN brand TEXT DEFAULT ''")
con.commit()
con.close()


@app.after_request
def cors(r):
    r.headers["Access-Control-Allow-Origin"] = "*"
    r.headers["Access-Control-Allow-Headers"] = "Content-Type"
    r.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    return r


# READ
@app.get("/api/products")
def get_products():
    con = db()
    rows = con.execute("SELECT * FROM products").fetchall()
    con.close()
    return jsonify([dict(r) for r in rows])


# CREATE
@app.post("/api/products")
def add_product():
    p = request.get_json()
    con = db()
    con.execute(
        "INSERT INTO products (name, price, stock, image, category, brand) VALUES (?, ?, ?, ?, ?, ?)",
        (p["name"], p["price"], p["stock"], p["image"], p.get("category", ""), p.get("brand", "")),
    )
    con.commit()
    con.close()
    return jsonify({"ok": True})


# UPDATE
@app.put("/api/products/<int:id>")
def update_product(id):
    p = request.get_json()
    con = db()
    con.execute(
        "UPDATE products SET name=?, price=?, stock=?, image=?, category=?, brand=? WHERE id=?",
        (p["name"], p["price"], p["stock"], p["image"], p.get("category", ""), p.get("brand", ""), id),
    )
    con.commit()
    con.close()
    return jsonify({"ok": True})


# DELETE
@app.delete("/api/products/<int:id>")
def delete_product(id):
    con = db()
    con.execute("DELETE FROM products WHERE id=?", (id,))
    con.commit()
    con.close()
    return jsonify({"ok": True})

PAYPAL_BASE = "https://api-m.sandbox.paypal.com"
PAYPAL_CLIENT_ID = os.environ.get("PAYPAL_CLIENT_ID", "")
PAYPAL_SECRET = os.environ.get("PAYPAL_SECRET", "")

con = db()
con.execute(
    "CREATE TABLE IF NOT EXISTS orders ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "paypal_id TEXT UNIQUE, items TEXT, total REAL, status TEXT)"
)
con.commit()
con.close()


def paypal_token():
    r = requests.post(
        PAYPAL_BASE + "/v1/oauth2/token",
        auth=(PAYPAL_CLIENT_ID, PAYPAL_SECRET),
        data={"grant_type": "client_credentials"},
    )
    return r.json()["access_token"]


@app.post("/api/paypal/create-order")
def create_order():
    if PAYPAL_CLIENT_ID == "" or PAYPAL_SECRET == "":
        return jsonify({"error": "PayPal keys are not set on the server"}), 500

    items = (request.get_json() or {}).get("items", [])
    if len(items) == 0:
        return jsonify({"error": "Cart is empty"}), 400

    con = db()
    cents = 0
    clean = []
    for it in items:
        row = con.execute("SELECT * FROM products WHERE id=?", (it["id"],)).fetchone()
        qty = int(it["qty"])
        if row is None or qty < 1 or qty > row["stock"]:
            con.close()
            return jsonify({"error": "Not enough stock for an item"}), 400
        cents = cents + round(row["price"] * 100) * qty
        clean.append({"id": row["id"], "qty": qty})

    total = "%d.%02d" % (cents // 100, cents % 100)
    payload = {
        "intent": "CAPTURE",
        "purchase_units": [{"amount": {"currency_code": "USD", "value": total}}],
    }
    r = requests.post(
        PAYPAL_BASE + "/v2/checkout/orders",
        json=payload,
        headers={"Authorization": "Bearer " + paypal_token()},
    )
    order = r.json()
    if "id" not in order:
        con.close()
        return jsonify({"error": "PayPal refused the order"}), 400

    con.execute(
        "INSERT INTO orders (paypal_id, items, total, status) VALUES (?, ?, ?, ?)",
        (order["id"], json.dumps(clean), cents / 100, "CREATED"),
    )
    con.commit()
    con.close()
    return jsonify({"id": order["id"]})


@app.post("/api/paypal/capture-order/<order_id>")
def capture_order(order_id):
    con = db()
    row = con.execute("SELECT * FROM orders WHERE paypal_id=?", (order_id,)).fetchone()
    if row is None:
        con.close()
        return jsonify({"error": "Unknown order"}), 404
    if row["status"] == "PAID":
        con.close()
        return jsonify({"status": "COMPLETED"})

    r = requests.post(
        PAYPAL_BASE + "/v2/checkout/orders/" + order_id + "/capture",
        json={},
        headers={"Authorization": "Bearer " + paypal_token()},
    )
    if r.json().get("status") != "COMPLETED":
        con.close()
        return jsonify({"status": "FAILED"}), 400

    for it in json.loads(row["items"]):
        con.execute("UPDATE products SET stock = stock - ? WHERE id=?", (it["qty"], it["id"]))
    con.execute("UPDATE orders SET status='PAID' WHERE paypal_id=?", (order_id,))
    con.commit()
    con.close()
    return jsonify({"status": "COMPLETED"})

app.run(port=5000)
