from flask import Flask, request, jsonify, send_file, render_template_string, redirect, url_for
from PIL import Image, ImageDraw, ImageFont
import io, uuid, random, time, threading, os

try:
    FONT = ImageFont.truetype("arial.ttf", 14)
except Exception:
    FONT = None

app = Flask(__name__)

CHALLENGES = {}
CLEANUP_SECONDS = 3600

REGISTERED_EMAILS = {
    "registered1@example.com",
    "registered2@example.com",
    "registered3@example.com",
    "snelderroland@gmail.com" 
}

GRID_CATEGORIES = {
    "traffic": (220, 30, 30),
    "car": (40, 90, 220),
    "bicycle": (20, 170, 20),
    "bus": (255, 140, 0),
    "crosswalk": (130, 40, 170)
}

GRID_SIZE = 3
TILE_PX = 120

PUZZLE_W = 320
PUZZLE_H = 140
PIECE_W = 60
PIECE_H = 60

REGISTER_HTML = """
<!doctype html>
<title>DEMO — Registration</title>
<h1>DEMO AUTH — Registration (Local)</h1>
<p><strong>Note:</strong> This page is a local synthetic demo. Not a real site.</p>

<form method="post" action="/en/register/business-info">
  <label>Email: <input name="email" type="email" required value="demo@example.com"/></label><br/><br/>
  <label>Demo captcha frequency:
    <select name="captcha">
      <option value="sometimes">Sometimes (mix registered & captcha)</option>
      <option value="always">Always show captcha for non-registered</option>
      <option value="never">Never show captcha</option>
    </select>
  </label><br/><br/>
  <button type="submit">Check email</button>
</form>

<hr/>
<p>Registered demo accounts (these will return "This account already exists"):</p>
<ul>
{% for e in reg %}
  <li>{{e}}</li>
{% endfor %}
</ul>
"""

ALREADY_HTML = """
<!doctype html>
<title>DEMO — Account Exists</title>
<h1>DEMO AUTH — Account exists</h1>
<p style="color:red"><strong>This account already exists; please log in.</strong></p>
<p>Email: {{email}}</p>
<p><a href="/en/register/business-info">Go back</a></p>
"""

CAPTCHA_PAGE_HTML = """
<!doctype html>
<title>DEMO — Captcha</title>
<h1>DEMO AUTH — Captcha challenge</h1>
<p>Challenge id: <strong>{{cid}}</strong></p>
<p>Instruction: <strong>{{instruction}}</strong></p>
<img src="{{img_url}}" alt="captcha" style="max-width:100%;border:1px solid #ddd" />
<p>For demo only: use API endpoints to verify the challenge programmatically.</p>
<p><a href="/en/register/business-info">Start over</a></p>
"""

SUCCESS_HTML = """
<!doctype html>
<title>DEMO — Verification</title>
<h1>DEMO AUTH — Success / Verification Page</h1>
<p>This simulates the post-registration verification / redirect page.</p>
<p>You reached: /en/register/verification-new-register</p>
<p><a href="/en/register/business-info">Back to register (demo)</a></p>
"""

def make_grid_image_and_solution(target_category):
    """Create a GRID_SIZE x GRID_SIZE image. Some tiles are of the target_category.
       Return (image_bytes, solution_indexes_list, instruction_text)"""
    size = GRID_SIZE * TILE_PX
    img = Image.new("RGB", (size, size), (240, 240, 245))
    draw = ImageDraw.Draw(img)

    try:
        if FONT:
            draw.text((6, 6), "DEMO GRID CAPTCHA", fill=(10, 10, 10), font=FONT)
        else:
            draw.text((6, 6), "DEMO GRID CAPTCHA", fill=(10, 10, 10))
    except Exception:
        pass

    positions = [(r, c) for r in range(GRID_SIZE) for c in range(GRID_SIZE)]
    random.shuffle(positions)
    target_count = random.randint(1, 3)
    target_positions = set(positions[:target_count])
    tiles = []
    categories_list = list(GRID_CATEGORIES.keys())
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            if (r, c) in target_positions:
                cat = target_category
            else:
                cat = random.choice([x for x in categories_list])
            tiles.append((r, c, cat))

    for (r, c, cat) in tiles:
        x0 = c * TILE_PX
        y0 = r * TILE_PX
        x1 = x0 + TILE_PX - 1
        y1 = y0 + TILE_PX - 1
        color = GRID_CATEGORIES.get(cat, (200, 200, 200))
        draw.rectangle([x0, y0, x1, y1], fill=color)
        label = cat.upper()
        text_x = x0 + 6
        text_y = y0 + 6
        if FONT:
            draw.text((text_x, text_y), label, fill=(255,255,255), font=FONT)
        else:
            draw.text((text_x, text_y), label, fill=(255,255,255))
        draw.rectangle([x0, y0, x1, y1], outline=(30,30,30))
    solution = [r * GRID_SIZE + c for (r, c) in target_positions]

    bio = io.BytesIO()
    img.save(bio, "PNG")
    bio.seek(0)
    return bio.getvalue(), solution, f"Select all tiles containing: {target_category.upper()}"

def make_puzzle_image_and_solution():
    """Create puzzle image - a base & a movable piece.
       Return (image_bytes, correct_offset_px, instruction) where offset is X coordinate of target slot."""
    base = Image.new("RGB", (PUZZLE_W, PUZZLE_H), (245,245,250))
    draw = ImageDraw.Draw(base)
    try:
        if FONT:
            draw.text((8,6), "DEMO PUZZLE CAPTCHA", fill=(10,10,10), font=FONT)
        else:
            draw.text((8,6), "DEMO PUZZLE CAPTCHA", fill=(10,10,10))
    except Exception:
        pass

    slot_x = random.randint(40, PUZZLE_W - PIECE_W - 40)
    slot_y = (PUZZLE_H - PIECE_H) // 2

    draw.rectangle([slot_x, slot_y, slot_x + PIECE_W, slot_y + PIECE_H], outline=(0,0,0), width=2)

    piece = Image.new("RGB", (PIECE_W, PIECE_H), (220, 40, 40))  # red piece
    piece_x = random.randint(10, PUZZLE_W - PIECE_W - 10)
    if abs(piece_x - slot_x) < 30:
        piece_x = (piece_x + 90) % (PUZZLE_W - PIECE_W)
    base.paste(piece, (piece_x, slot_y))

    bio = io.BytesIO()
    base.save(bio, "PNG")
    bio.seek(0)
    return bio.getvalue(), slot_x, "Slide the piece to the target slot."

@app.route("/en/register/business-info", methods=["GET", "POST"])
def register_page():
    """Browser-visible registration form. HTML flow only for demo visual."""
    if request.method == "GET":
        return render_template_string(REGISTER_HTML, reg=sorted(list(REGISTERED_EMAILS)))
    else:
        email = request.form.get("email", "").strip().lower()
        captcha_policy = request.form.get("captcha", "sometimes")
        if email in REGISTERED_EMAILS:
            return render_template_string(ALREADY_HTML, email=email)
        do_captcha = (captcha_policy == "always") or (captcha_policy == "sometimes" and random.random() < 0.6)
        if not do_captcha:
            return redirect("/en/register/verification-new-register")
        ctype = random.choice(["grid", "puzzle"])
        cid = str(uuid.uuid4())
        if ctype == "grid":
            target = random.choice(list(GRID_CATEGORIES.keys()))
            img_b, sol, instruction = make_grid_image_and_solution(target)
            CHALLENGES[cid] = {
                "type": "grid", "created": time.time(), "solution": sol, "target": target, "image": img_b, "attempts": []
            }
        else:
            img_b, slot_x, instruction = make_puzzle_image_and_solution()
            CHALLENGES[cid] = {
                "type": "puzzle", "created": time.time(), "solution": {"offset": slot_x}, "image": img_b, "attempts": []
            }
        img_url = f"/captcha/{cid}"
        return render_template_string(CAPTCHA_PAGE_HTML, cid=cid, img_url=img_url, instruction=instruction)

@app.route("/en/register/verification-new-register")
def verification_page():
    return SUCCESS_HTML

@app.route("/api/check_email", methods=["POST"])
def api_check_email():
    data = request.get_json(force=True)
    email = (data.get("email") or "").strip().lower()
    if not email:
        return jsonify({"error": "missing email"}), 400
    if email in REGISTERED_EMAILS:
        return jsonify({
            "registered": True,
            "message": "This account already exists; please log in."
        })
    ctype = random.choice(["grid", "puzzle"])
    cid = str(uuid.uuid4())
    if ctype == "grid":
        target = random.choice(list(GRID_CATEGORIES.keys()))
        img_b, sol, instruction = make_grid_image_and_solution(target)
        CHALLENGES[cid] = {
            "type": "grid", "created": time.time(), "solution": sol, "target": target, "image": img_b, "attempts": []
        }
    else:
        img_b, slot_x, instruction = make_puzzle_image_and_solution()
        CHALLENGES[cid] = {
            "type": "puzzle", "created": time.time(), "solution": {"offset": slot_x}, "image": img_b, "attempts": []
        }
    return jsonify({
        "registered": False,
        "challenge": {
            "id": cid,
            "type": CHALLENGES[cid]["type"],
            "image_url": f"/captcha/{cid}",
            "instruction": instruction,
            **({"target": CHALLENGES[cid]["target"]} if CHALLENGES[cid]["type"] == "grid" else {})
        }
    })

@app.route("/captcha/<cid>")
def captcha_image(cid):
    data = CHALLENGES.get(cid)
    if not data:
        return "Not found", 404
    return send_file(io.BytesIO(data["image"]), mimetype="image/png")

@app.route("/api/verify", methods=["POST"])
def api_verify():
    payload = request.get_json(force=True)
    cid = payload.get("id")
    data = CHALLENGES.get(cid)
    if not data:
        return jsonify({"ok": False, "error": "not found"}), 404
    data["attempts"].append({"time": time.time(), "payload": payload})
    if data["type"] == "grid":
        selected = payload.get("selected", []) or []
        sel_set = set(int(x) for x in selected)
        sol_set = set(int(x) for x in data["solution"])
        if sel_set == sol_set:
            data["solved"] = True
            return jsonify({"ok": True, "redirect": "/en/register/verification-new-register"})
        else:
            return jsonify({"ok": False, "error": "incorrect"})
    else:
        try:
            offset = int(payload.get("offset", -9999))
        except Exception:
            offset = -9999
        correct = data["solution"]["offset"]
        if abs(offset - correct) <= 8:
            data["solved"] = True
            return jsonify({"ok": True, "redirect": "/en/register/verification-new-register"})
        else:
            return jsonify({"ok": False, "error": "incorrect", "correct": correct})

@app.route("/api/status/<cid>")
def api_status(cid):
    d = CHALLENGES.get(cid)
    if not d:
        return jsonify({"found": False}), 404
    return jsonify({"found": True, "type": d["type"], "solved": d.get("solved", False), "attempts": d["attempts"]})

def cleanup_loop():
    while True:
        now = time.time()
        to_remove = []
        for k, v in list(CHALLENGES.items()):
            if now - v["created"] > CLEANUP_SECONDS:
                to_remove.append(k)
        for k in to_remove:
            del CHALLENGES[k]
        time.sleep(60)

if __name__ == "__main__":
    print("Starting DEMO AUTH server at http://127.0.0.1:5000 (DEMO only)")
    threading.Thread(target=cleanup_loop, daemon=True).start()
    app.run(port=5000, debug=False)
