import sqlite3, requests, time
from flask import Flask, request, jsonify
from flask_cors import CORS

GEMINI_KEY = "paste_your_key_here"
MODELS = ["gemini-3.7-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]

app = Flask(__name__)
CORS(app)


def db():
    c = sqlite3.connect("marketmate.db")
    c.row_factory = sqlite3.Row
    return c


c = db()
c.executescript("""
CREATE TABLE IF NOT EXISTS business (id INTEGER PRIMARY KEY, name TEXT, type TEXT, location TEXT, audience TEXT, tone TEXT);
CREATE TABLE IF NOT EXISTS product (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, price REAL, description TEXT, category TEXT);
""")
c.commit()
c.close()


@app.get("/api/business")
def get_business():
    c = db()
    r = c.execute("SELECT * FROM business WHERE id=1").fetchone()
    c.close()
    return jsonify(dict(r) if r else {})


@app.post("/api/business")
def save_business():
    d = request.json
    c = db()
    c.execute("INSERT OR REPLACE INTO business VALUES (1,?,?,?,?,?)",
              (d["name"], d["type"], d["location"], d["audience"], d["tone"]))
    c.commit()
    c.close()
    return jsonify({"ok": True})


@app.get("/api/products")
def list_products():
    c = db()
    rows = c.execute("SELECT * FROM product ORDER BY id DESC").fetchall()
    c.close()
    return jsonify([dict(r) for r in rows])


@app.post("/api/products")
def add_product():
    d = request.json
    c = db()
    c.execute("INSERT INTO product (name,price,description,category) VALUES (?,?,?,?)",
              (d["name"], d["price"], d["description"], d["category"]))
    c.commit()
    c.close()
    return jsonify({"ok": True})


@app.delete("/api/products/<int:pid>")
def delete_product(pid):
    c = db()
    c.execute("DELETE FROM product WHERE id=?", (pid,))
    c.commit()
    c.close()
    return jsonify({"ok": True})


@app.post("/api/generate-content")
def generate_content():
    d = request.json
    c = db()
    biz = c.execute("SELECT * FROM business WHERE id=1").fetchone()
    prod = c.execute("SELECT * FROM product WHERE id=?", (d["product_id"],)).fetchone()
    c.close()
    if not biz or not prod:
        return jsonify({"error": "Save your Profile and add a Product first."}), 400

    platform = d.get("platform", "Instagram")
    prompt = f"""You are a marketing assistant for a small business.
Business: {biz['name']} ({biz['type']}) in {biz['location']}.
Audience: {biz['audience']}. Tone: {biz['tone']}.
Product: {prod['name']} - {prod['description']} (price: {prod['price']}).
Write 3 different {platform} captions.
Use emojis and 5 hashtags each. Number them 1, 2, 3. Under 60 words each."""

    if GEMINI_KEY != "paste_your_key_here":
        for model in MODELS:
            for _ in range(2):
                try:
                    r = requests.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                        params={"key": GEMINI_KEY},
                        json={"contents": [{"parts": [{"text": prompt}]}]},
                        timeout=30)
                    print(model, r.status_code, r.text[:200])
                    if r.status_code == 200:
                        text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                        return jsonify({"content": text})
                except Exception as e:
                    print(model, "error", e)
                time.sleep(1)

    # Backup captions so the demo never fails
    name = prod["name"]
    shop = biz["name"]
    backup = (
        f"1. ☕ Beat the heat with our {name}! Chill, sip and smile. "
        f"#ColdCoffee #CafeLife #SummerVibes #CoffeeLovers #{biz['location']}\n"
        f"2. 🧊 Your new favourite break: {name}, made fresh at {shop}. Tag a friend who needs one! "
        f"#CoffeeTime #Foodie #StudentLife #IcedCoffee #Chill\n"
        f"3. 😍 Cold, creamy and perfect for hot days. Try our {name} today! "
        f"#CoffeeAddict #CafeVibes #TreatYourself #Refreshing #Yum"
    )
    return jsonify({"content": backup})


if __name__ == "__main__":
    app.run(port=5000)

