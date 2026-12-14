import base64, io, json, sqlite3
from flask import Flask, jsonify, request, send_file, render_template

DB = "spicy.db"
app = Flask(__name__)


# ---------- Custom singly linked list (no built-in list/deque underneath) ----------
class Node:
    __slots__ = ("data", "next")

    def __init__(self, data, nxt=None):
        self.data, self.next = data, nxt


class LinkedList:
    def __init__(self, items=()):
        self.head, self.size = None, 0
        for x in items:
            self.append(x)

    def append(self, data):
        node = Node(data)
        if not self.head:
            self.head = node
        else:
            cur = self.head
            while cur.next:
                cur = cur.next
            cur.next = node
        self.size += 1

    def insert(self, index, data):
        if index <= 0 or not self.head:
            self.head = Node(data, self.head)
        else:
            prev = self._node(min(index, self.size) - 1)
            prev.next = Node(data, prev.next)
        self.size += 1

    def remove(self, index):
        if not 0 <= index < self.size:
            return None
        if index == 0:
            node, self.head = self.head, self.head.next
        else:
            prev = self._node(index - 1)
            node, prev.next = prev.next, prev.next.next
        self.size -= 1
        return node.data

    def move(self, src, dst):
        data = self.remove(src)
        if data is not None:
            self.insert(dst, data)

    def find(self, pred):
        cur, i = self.head, 0
        while cur:
            if pred(cur.data):
                return i, cur.data
            cur, i = cur.next, i + 1
        return -1, None

    def _node(self, index):
        cur = self.head
        for _ in range(index):
            cur = cur.next
        return cur

    def __iter__(self):
        cur = self.head
        while cur:
            yield cur.data
            cur = cur.next

    def to_array(self):  # the only place we leave the linked structure: JSON output
        return [x for x in self]


# ---------- Database ----------
def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


SEED = [
    ("Nashville Hot Chicken", "Crisp, fried, and painted in cayenne fire.",
     "Born in Nashville, Tennessee, hot chicken is buttermilk-brined fried chicken brushed with a lard-and-cayenne paste. It is served on white bread with pickles to cool the burn.",
     [["2 lb", "chicken thighs"], ["1 cup", "buttermilk"], ["1½ cups", "flour"], ["3 tbsp", "cayenne pepper"], ["½ cup", "hot frying oil"], ["1 tsp", "smoked paprika"], ["8", "dill pickle slices"]],
     ["Brine the chicken in buttermilk and hot sauce for 4 hours.", "Dredge in seasoned flour, then buttermilk, then flour again.", "Fry at 170°C (340°F) for 12–15 minutes until deep golden.", "Whisk cayenne, paprika and sugar into ½ cup of the hot frying oil.", "Brush the paste over the chicken and serve on white bread with pickles."]),
    ("Mapo Tofu", "Numbing Sichuan peppercorn heat in silky tofu.",
     "A Sichuan classic of soft tofu and minced beef in a bright red sauce of doubanjiang and chili oil. Its signature is ma la: numbing from peppercorn, hot from chili.",
     [["400 g", "soft tofu, cubed"], ["100 g", "minced beef"], ["2 tbsp", "doubanjiang"], ["1 tsp", "Sichuan peppercorn, ground"], ["2 tbsp", "chili oil"], ["3", "garlic cloves"], ["2", "spring onions"]],
     ["Blanch tofu in salted water for 2 minutes and drain.", "Fry the beef until crisp, then add doubanjiang and garlic.", "Pour in 1 cup stock and slide in the tofu.", "Simmer 5 minutes; thicken with a cornstarch slurry.", "Finish with chili oil, peppercorn and spring onions."]),
    ("Lamb Vindaloo", "A Goan curry with a vinegar-sharp kick.",
     "Derived from the Portuguese carne de vinha d'alhos, vindaloo became a Goan curry of chilies, vinegar and garlic. It tastes best the day after it is cooked.",
     [["800 g", "lamb shoulder"], ["6", "dried Kashmiri chilies"], ["3 tbsp", "white vinegar"], ["1 tbsp", "cumin seeds"], ["6", "garlic cloves"], ["1 inch", "ginger"], ["2", "onions, sliced"]],
     ["Grind chilies, cumin, garlic, ginger and vinegar into a paste.", "Marinate the lamb in the paste overnight.", "Brown the onions, add the lamb and its marinade.", "Cover and simmer on low for 90 minutes.", "Rest, then serve with rice."]),
]


def init():
    c = db()
    c.execute("""CREATE TABLE IF NOT EXISTS dishes(
        id INTEGER PRIMARY KEY AUTOINCREMENT, pos INTEGER, kind TEXT, parent_id INTEGER,
        name TEXT, tagline TEXT, overview TEXT, note TEXT, image TEXT,
        ingredients TEXT, steps TEXT, snapshot TEXT)""")
    if "extra" not in [r[1] for r in c.execute("PRAGMA table_info(dishes)")]:
        c.execute("ALTER TABLE dishes ADD COLUMN extra TEXT DEFAULT '[]'")
    if not c.execute("SELECT 1 FROM dishes").fetchone():
        for i, (n, t, o, ing, st) in enumerate(SEED):
            content = dict(name=n, tagline=t, overview=o, note="", image="", ingredients=ing, steps=st)
            c.execute("INSERT INTO dishes(pos,kind,name,tagline,overview,note,image,ingredients,steps,snapshot) VALUES(?,?,?,?,?,?,?,?,?,?)",
                      (i, "original", n, t, o, "", "", json.dumps(ing), json.dumps(st), json.dumps(content)))
    c.commit()
    c.close()


def dish_list(c):
    rows = c.execute("SELECT * FROM dishes ORDER BY pos").fetchall()
    return LinkedList(rows)


def renumber(c, ll):
    for i, r in enumerate(ll):
        c.execute("UPDATE dishes SET pos=? WHERE id=?", (i, r["id"]))


def clean_pairs(items):  # ingredients / steps pass through linked lists so order ops live in Python
    ll = LinkedList(x for x in items if any(str(p).strip() for p in (x if isinstance(x, list) else [x])))
    return ll.to_array()


def clean_slides(items):  # custom slides are kept in a linked list too
    ll = LinkedList()
    for x in items:
        ll.append({"title": (x.get("title") or "Untitled slide").strip(), "body": x.get("body", ""), "image": x.get("image", "")})
    return ll.to_array()


def as_dict(r):
    d = dict(r)
    d["ingredients"] = json.loads(d["ingredients"])
    d["steps"] = json.loads(d["steps"])
    d["extra"] = json.loads(d.get("extra") or "[]")
    d.pop("snapshot", None)
    return d


@app.route("/")
def index():
    return render_template("index.html")


@app.get("/api/dishes")
def api_list():
    c = db()
    out = [{k: r[k] for k in ("id", "kind", "name", "image", "parent_id")} for r in dish_list(c)]
    c.close()
    return jsonify(out)


@app.get("/api/chain")
def api_chain():
    c = db()
    ids = [r["id"] for r in dish_list(c)]
    names = {r["id"]: r["name"] for r in dish_list(c)}
    c.close()
    nodes = [{"id": i, "name": names[i], "next": ids[k + 1] if k + 1 < len(ids) else None} for k, i in enumerate(ids)]
    return jsonify({"head": ids[0] if ids else None, "nodes": nodes})


@app.get("/api/dishes/<int:i>")
def api_get(i):
    c = db()
    r = c.execute("SELECT * FROM dishes WHERE id=?", (i,)).fetchone()
    c.close()
    return (jsonify(as_dict(r)) if r else ("", 404))


@app.post("/api/dishes")
def api_create():
    b, c = request.json, db()
    name = (b.get("name") or "Untitled dish").strip()
    parent = b.get("parent_id")
    if parent:
        src = c.execute("SELECT * FROM dishes WHERE id=?", (parent,)).fetchone()
        content = dict(name=name, tagline=src["tagline"], overview=src["overview"], note="", image=src["image"],
                       ingredients=json.loads(src["ingredients"]), steps=json.loads(src["steps"]))
        kind = "revised"
        extra = json.loads(src["extra"] or "[]")
        content["extra"] = extra
    else:
        content = dict(name=name, tagline="Add a short tagline", overview="Describe this dish.", note="", image="",
                       ingredients=[["1 cup", "ingredient"]], steps=["First step"])
        kind = "original"
        extra = []
    ll = dish_list(c)
    cur = c.execute("INSERT INTO dishes(pos,kind,parent_id,name,tagline,overview,note,image,ingredients,steps,snapshot) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (ll.size, kind, parent, name, content["tagline"], content["overview"], "", content["image"],
                     json.dumps(content["ingredients"]), json.dumps(content["steps"]), json.dumps(content)))
    c.execute("UPDATE dishes SET extra=? WHERE id=?", (json.dumps(extra), cur.lastrowid))
    c.commit()
    r = c.execute("SELECT * FROM dishes WHERE id=?", (cur.lastrowid,)).fetchone()
    c.close()
    return jsonify(as_dict(r))


@app.put("/api/dishes/<int:i>")
def api_update(i):
    b, c = request.json, db()
    c.execute("UPDATE dishes SET name=?,tagline=?,overview=?,note=?,image=?,ingredients=?,steps=?,extra=? WHERE id=?",
              ((b.get("name") or "Untitled").strip(), b.get("tagline", ""), b.get("overview", ""), b.get("note", ""),
               b.get("image", ""), json.dumps(clean_pairs(b.get("ingredients", []))),
               json.dumps(clean_pairs(b.get("steps", []))), json.dumps(clean_slides(b.get("extra", []))), i))
    c.commit()
    r = c.execute("SELECT * FROM dishes WHERE id=?", (i,)).fetchone()
    c.close()
    return jsonify(as_dict(r))


@app.post("/api/dishes/<int:i>/reset")
def api_reset(i):
    c = db()
    s = json.loads(c.execute("SELECT snapshot FROM dishes WHERE id=?", (i,)).fetchone()["snapshot"])
    c.execute("UPDATE dishes SET tagline=?,overview=?,note=?,image=?,ingredients=?,steps=?,extra=? WHERE id=?",
              (s["tagline"], s["overview"], s["note"], s["image"], json.dumps(s["ingredients"]), json.dumps(s["steps"]), json.dumps(s.get("extra", [])), i))
    c.commit()
    r = c.execute("SELECT * FROM dishes WHERE id=?", (i,)).fetchone()
    c.close()
    return jsonify(as_dict(r))


@app.delete("/api/dishes/<int:i>")
def api_delete(i):
    c = db()
    ll = dish_list(c)
    idx, _ = ll.find(lambda r: r["id"] == i)
    ll.remove(idx)
    c.execute("DELETE FROM dishes WHERE id=?", (i,))
    c.execute("DELETE FROM dishes WHERE parent_id=?", (i,))  # revisions of a deleted original go too
    renumber(c, ll)
    c.commit()
    c.close()
    return jsonify(ok=True)


# ---------- Export ----------
def image_bytes(d):
    img = d.get("image") or ""
    if img.startswith("data:image/") and "svg" not in img[:30]:
        return base64.b64decode(img.split(",", 1)[1])
    return None


def slides(d):
    ing = [f"{q}  {n}".strip() for q, n in d["ingredients"]]
    steps = [f"{k + 1}. {s}" for k, s in enumerate(d["steps"])]
    ov = d["overview"] + (f"\n\nMy twist: {d['note']}" if d["note"] else "")
    base = [("Dish", d["name"], [d["tagline"]]), ("Overview", "Overview", ov.split("\n")),
            ("Ingredients", "Ingredients", ing), ("Procedure", "Procedure", steps)]
    return base + [("Custom", x["title"], x["body"].split("\n")) for x in d["extra"]]


@app.get("/api/dishes/<int:i>/export/<fmt>")
def api_export(i, fmt):
    c = db()
    d = as_dict(c.execute("SELECT * FROM dishes WHERE id=?", (i,)).fetchone())
    c.close()
    buf, raw = io.BytesIO(), image_bytes(d)
    ims = [raw, None, None, None] + [image_bytes(x) for x in d["extra"]]
    if fmt == "pdf":
        from reportlab.lib.pagesizes import landscape, A4
        from reportlab.pdfgen import canvas
        from reportlab.lib.utils import ImageReader, simpleSplit
        W, H = landscape(A4)
        pdf = canvas.Canvas(buf, pagesize=(W, H))
        for k, (_, title, lines) in enumerate(slides(d)):
            im = ims[k]
            pdf.setFillColorRGB(.08, .13, .11); pdf.rect(0, H - 70, W, 70, fill=1, stroke=0)
            pdf.setFillColorRGB(1, 1, 1); pdf.setFont("Helvetica-Bold", 26); pdf.drawString(40, H - 45, title)
            pdf.setFillColorRGB(.1, .1, .1)
            y = H - 110
            floor = 40
            if k == 0 and im:
                pdf.drawImage(ImageReader(io.BytesIO(im)), 40, 60, W - 80, H - 260, preserveAspectRatio=True, anchor="c")
                y = 40
                pdf.setFont("Helvetica", 16); pdf.drawString(40, y, lines[0])
                lines = []
            elif im:
                pdf.drawImage(ImageReader(io.BytesIO(im)), 40, 40, W - 80, 210, preserveAspectRatio=True, anchor="c")
                floor = 270
            pdf.setFont("Helvetica", 15)
            for ln in lines:
                for part in simpleSplit(ln, "Helvetica", 15, W - 80) or [""]:
                    if y < floor: break
                    pdf.drawString(40, y, part); y -= 22
            pdf.showPage()
        pdf.save()
        mime, name = "application/pdf", d["name"] + ".pdf"
    elif fmt == "pptx":
        from pptx import Presentation
        from pptx.util import Inches, Pt
        from pptx.dml.color import RGBColor
        p = Presentation(); p.slide_width, p.slide_height = Inches(13.33), Inches(7.5)
        for k, (_, title, lines) in enumerate(slides(d)):
            im = ims[k]
            s = p.slides.add_slide(p.slide_layouts[6])
            bar = s.shapes.add_shape(1, 0, 0, p.slide_width, Inches(1.1)); bar.fill.solid()
            bar.fill.fore_color.rgb = RGBColor(0x14, 0x20, 0x1C); bar.line.fill.background()
            t = s.shapes.add_textbox(Inches(.6), Inches(.2), Inches(12), Inches(.8)).text_frame
            t.text = title; t.paragraphs[0].font.size = Pt(34); t.paragraphs[0].font.bold = True
            t.paragraphs[0].font.color.rgb = RGBColor(255, 255, 255)
            top, tw = 1.5, 12
            if k == 0 and im:
                s.shapes.add_picture(io.BytesIO(im), Inches(.6), Inches(1.4), height=Inches(4.6)); top = 6.2
            elif im:
                s.shapes.add_picture(io.BytesIO(im), Inches(8.4), Inches(1.5), width=Inches(4.4)); tw = 7.5
            tf = s.shapes.add_textbox(Inches(.6), Inches(top), Inches(tw), Inches(5.5 if top < 2 else 1)).text_frame
            tf.word_wrap = True
            for n, ln in enumerate(lines):
                para = tf.paragraphs[0] if n == 0 else tf.add_paragraph()
                para.text = ln; para.font.size = Pt(22 if k else 24)
        p.save(buf)
        mime, name = "application/vnd.openxmlformats-officedocument.presentationml.presentation", d["name"] + ".pptx"
    else:
        return "", 400
    buf.seek(0)
    return send_file(buf, mimetype=mime, as_attachment=True, download_name=name)


init()
if __name__ == "__main__":
    app.run(debug=True)
