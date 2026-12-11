import os
import psycopg
from flask import Flask, jsonify, request

app = Flask(__name__)
DB_URL = os.getenv("DATABASE_URL", "postgresql://bank:bank@db:5432/bank")
VERSION = os.getenv("VERSION", "dev")


def query(sql, args=()):
    with psycopg.connect(DB_URL) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS payments (id SERIAL PRIMARY KEY, name TEXT, amount NUMERIC)")
        cur = conn.execute(sql, args)
        return cur.fetchall() if cur.description else None


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/version")
def version():
    return {"version": VERSION}


@app.get("/api/payments")
def list_payments():
    rows = query("SELECT id, name, amount::float FROM payments ORDER BY id DESC")
    return jsonify([{"id": r[0], "name": r[1], "amount": r[2]} for r in rows])


@app.post("/api/payments")
def add_payment():
    data = request.get_json()
    query("INSERT INTO payments (name, amount) VALUES (%s, %s)", (data["name"], data["amount"]))
    return {"saved": True}, 201
