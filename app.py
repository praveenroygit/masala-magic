import os
import stripe
from flask import Flask, redirect, request, render_template_string
from dotenv import load_dotenv

load_dotenv()
stripe.api_key = os.getenv("STRIPE_SECRET_KEY")
app = Flask(__name__)

RETAILERS = [
    {"id": "dubai", "name": "Spice Bazaar", "city": "Dubai", "cur": "aed", "sym": "AED", "unit": 9000, "stock": 12, "daily": 8},
    {"id": "london", "name": "Curry Corner", "city": "London", "cur": "gbp", "sym": "GBP", "unit": 1900, "stock": 40, "daily": 10},
    {"id": "newyork", "name": "Desi Mart", "city": "New York", "cur": "usd", "sym": "USD", "unit": 2400, "stock": 90, "daily": 9},
]
CASES = 5
PACKS_PER_CASE = 24
PAID = []
SEEN = set()

PAGE = """
<html><body style="font-family:Arial;max-width:600px;margin:20px auto;padding:10px">
<h2>Masala Magic Exports - Reorder Dashboard</h2>
{% if paid %}<div style="background:#d4f8d4;padding:10px;border-radius:6px">✅ Payment received. Stock updated!</div>{% endif %}
{% for r in retailers %}
<div style="border:1px solid #ccc;border-radius:8px;padding:12px;margin:10px 0">
  <b>{{ r.name }}</b> ({{ r.city }})<br>
  Stock: {{ r.stock }} packs | Days left: {{ r.days }} {{ r.flag }}<br><br>
  <a href="/pay/{{ r.id }}"><button style="padding:10px;font-size:16px">
  Reorder {{ cases }} cases - pay {{ r.sym }} {{ r.total }}</button></a>
</div>
{% endfor %}
<h3>Payments received</h3>
{% if not payments %}<p>None yet.</p>{% endif %}
{% for p in payments %}<p>💰 {{ p.name }}: {{ p.cur }} {{ p.amt }}</p>{% endfor %}
<a href="/reset">Reset demo</a>
</body></html>
"""

@app.route("/")
def home():
    items = []
    for r in RETAILERS:
        days = round(r["stock"] / r["daily"], 1)
        flag = "🔴" if days < 2 else ("🟡" if days < 5 else "🟢")
        items.append({**r, "days": days, "flag": flag, "total": r["unit"] * CASES / 100})
    return render_template_string(PAGE, retailers=items, cases=CASES,
                                  payments=PAID, paid=request.args.get("paid"))

@app.route("/pay/<rid>")
def pay(rid):
    r = next(x for x in RETAILERS if x["id"] == rid)
    base = request.host_url.rstrip("/")
    session = stripe.checkout.Session.create(
        mode="payment",
        metadata={"rid": r["id"]},
        line_items=[{
            "quantity": CASES,
            "price_data": {
                "currency": r["cur"],
                "unit_amount": r["unit"],
                "product_data": {"name": "Masala Case (24 packs) - " + r["name"]},
            },
        }],
        success_url=base + "/success?session_id={CHECKOUT_SESSION_ID}",
        cancel_url=base + "/",
    )
    return redirect(session.url, code=303)

@app.route("/success")
def success():
    sid = request.args.get("session_id")
    s = stripe.checkout.Session.retrieve(sid)
    if s["payment_status"] == "paid" and sid not in SEEN:
        SEEN.add(sid)
        r = next(x for x in RETAILERS if x["id"] == s["metadata"]["rid"])
        r["stock"] += CASES * PACKS_PER_CASE
        PAID.append({"name": r["name"], "cur": s["currency"].upper(), "amt": s["amount_total"] / 100})
    return redirect("/?paid=1")

@app.route("/reset")
def reset():
    stock = {"dubai": 12, "london": 40, "newyork": 90}
    for r in RETAILERS:
        r["stock"] = stock[r["id"]]
    PAID.clear()
    SEEN.clear()
    return redirect("/")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5001)))
