"""Pothole labelling service (browser-only) for the Zambian dashcam evaluation set.

A small FastAPI + SQLite app that runs beside the Road Condition Monitor on the DataLab server
(https://datalab.unza.zm/apps/pothole-labelling/). Annotators sign in with their own account, see their own batch,
correct the detector's pre-labels (boxes `pothole` / `ignore`, frame tags) and save. Admins see progress and export.
Item kinds: `frame` (G1 boxes), `g2` (boxes with a pothole ID per stretch), `g3` (overlay transcription),
`photo` (one answer per close-up photo, on photo.html; see prepare_photo_check.py).
Box classes: `pothole`, `ignore` and `blur` (a face or number plate that EgoBlur missed; blurred before release, not a label).
Admin review (session 04, December 6, 2026): `GET /api/review` lists every item of a wave with whether the admin has
reviewed it and, for double-labelled frames, why the two labels disagree; the admin's saved annotation of an item is
the adjudicated label.
Environment: LABEL_DB (SQLite path), LABEL_IMAGES (image folder), LABEL_SECRET (cookie signing key)."""
import base64, hashlib, hmac, json, os, secrets, sqlite3, time
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

DB = os.environ.get('LABEL_DB', 'data/labelling.sqlite')
IMG = os.environ.get('LABEL_IMAGES', 'data/images')
SECRET = os.environ.get('LABEL_SECRET', 'dev-only-secret').encode()
COOKIE = 'plab'
COOKIE_PATH = os.environ.get('LABEL_COOKIE_PATH', '/apps/pothole-labelling/')
SESSION_DAYS = 14
PHOTO_ANSWERS = ('damage', 'patch', 'vehicle', 'no_damage', 'unclear')
app = FastAPI(title='Pothole labelling', docs_url=None, redoc_url=None, openapi_url=None)

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, name TEXT, pw TEXT, role TEXT);
CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, kind TEXT, wave INTEGER, image TEXT, width INTEGER, height INTEGER,
  prelabels TEXT, meta TEXT);
CREATE TABLE IF NOT EXISTS assignments(item_id TEXT, user_id INTEGER, ord INTEGER, overlap INTEGER,
  PRIMARY KEY(item_id, user_id));
CREATE TABLE IF NOT EXISTS annotations(item_id TEXT, user_id INTEGER, boxes TEXT, tags TEXT, fields TEXT,
  saved_at REAL, seconds REAL, PRIMARY KEY(item_id, user_id));
"""


def db():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA journal_mode=WAL')
    return c


def init():
    os.makedirs(os.path.dirname(DB) or '.', exist_ok=True)
    with db() as c:
        c.executescript(SCHEMA)


init()


# ---------- passwords and sessions ----------
def hash_pw(pw: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac('sha256', pw.encode(), salt.encode(), 200_000).hex()
    return f'pbkdf2${salt}${h}'


def check_pw(pw: str, stored: str) -> bool:
    _, salt, h = stored.split('$')
    return hmac.compare_digest(hash_pw(pw, salt).split('$')[2], h)


def sign(uid: int) -> str:
    body = f'{uid}:{int(time.time()) + SESSION_DAYS * 86400}'
    mac = hmac.new(SECRET, body.encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f'{body}:{mac}'.encode()).decode()


def unsign(tok: str) -> Optional[int]:
    try:
        uid, exp, mac = base64.urlsafe_b64decode(tok.encode()).decode().split(':')
    except Exception:
        return None
    good = hmac.new(SECRET, f'{uid}:{exp}'.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(good, mac) or int(exp) < time.time():
        return None
    return int(uid)


def user(request: Request):
    uid = unsign(request.cookies.get(COOKIE, ''))
    if uid is None:
        raise HTTPException(401, 'Please sign in')
    with db() as c:
        u = c.execute('SELECT id, username, name, role FROM users WHERE id=?', (uid,)).fetchone()
    if not u:
        raise HTTPException(401, 'Please sign in')
    return dict(u)


def admin(u=Depends(user)):
    if u['role'] != 'admin':
        raise HTTPException(403, 'Admins only')
    return u


# ---------- API ----------
class Login(BaseModel):
    username: str
    password: str


@app.post('/api/login')
def login(body: Login, response: Response):
    with db() as c:
        u = c.execute('SELECT * FROM users WHERE username=?', (body.username.strip().lower(),)).fetchone()
    if not u or not check_pw(body.password, u['pw']):
        time.sleep(1)
        raise HTTPException(401, 'Wrong username or password')
    response.set_cookie(COOKIE, sign(u['id']), max_age=SESSION_DAYS * 86400, httponly=True, secure=True,
                        samesite='strict', path=COOKIE_PATH)
    return {'ok': True}


@app.post('/api/logout')
def logout(response: Response):
    response.delete_cookie(COOKIE, path=COOKIE_PATH)
    return {'ok': True}


class NewPw(BaseModel):
    current: str
    new: str


@app.post('/api/password')
def change_password(body: NewPw, u=Depends(user)):
    if len(body.new) < 8:
        raise HTTPException(400, 'The new password must have at least 8 characters')
    with db() as c:
        row = c.execute('SELECT pw FROM users WHERE id=?', (u['id'],)).fetchone()
        if not check_pw(body.current, row['pw']):
            time.sleep(1)
            raise HTTPException(400, 'Your current password is wrong')
        c.execute('UPDATE users SET pw=? WHERE id=?', (hash_pw(body.new), u['id']))
    return {'ok': True}


@app.get('/api/me')
def me(u=Depends(user)):
    return u


@app.get('/api/queue')
def queue(u=Depends(user)):
    """The annotator's own items in order, with done/not done."""
    with db() as c:
        rows = c.execute("""SELECT a.item_id, a.ord, i.kind, i.wave, (n.saved_at IS NOT NULL) AS done
            FROM assignments a JOIN items i ON i.id=a.item_id
            LEFT JOIN annotations n ON n.item_id=a.item_id AND n.user_id=a.user_id
            WHERE a.user_id=? ORDER BY i.wave, a.ord""", (u['id'],)).fetchall()
    return [dict(r) for r in rows]


def can_see(c, u, item_id):
    if u['role'] == 'admin':
        return True
    return c.execute('SELECT 1 FROM assignments WHERE item_id=? AND user_id=?', (item_id, u['id'])).fetchone() is not None


@app.get('/api/item/{item_id}')
def item(item_id: str, as_user: Optional[int] = None, u=Depends(user)):
    with db() as c:
        if not can_see(c, u, item_id):
            raise HTTPException(404, 'Not in your batch')
        it = c.execute('SELECT * FROM items WHERE id=?', (item_id,)).fetchone()
        if not it:
            raise HTTPException(404, 'No such item')
        who = as_user if (as_user and u['role'] == 'admin') else u['id']
        an = c.execute('SELECT * FROM annotations WHERE item_id=? AND user_id=?', (item_id, who)).fetchone()
        others = []
        if u['role'] == 'admin':
            others = [dict(r) for r in c.execute("""SELECT n.user_id, s.username, n.boxes, n.tags, n.fields, n.saved_at
                FROM annotations n JOIN users s ON s.id=n.user_id WHERE n.item_id=?""", (item_id,))]
    d = dict(it)
    d['prelabels'] = json.loads(d['prelabels'] or '[]')
    d['meta'] = json.loads(d['meta'] or '{}')
    d['annotation'] = None if not an else {k: json.loads(an[k] or 'null') for k in ('boxes', 'tags', 'fields')}
    d['others'] = others
    return d


@app.get('/api/image/{item_id}')
def image(item_id: str, u=Depends(user)):
    with db() as c:
        if not can_see(c, u, item_id):
            raise HTTPException(404, 'Not in your batch')
        it = c.execute('SELECT image FROM items WHERE id=?', (item_id,)).fetchone()
    if not it:
        raise HTTPException(404, 'No such item')
    p = os.path.realpath(os.path.join(IMG, it['image']))
    if not p.startswith(os.path.realpath(IMG) + os.sep) or not os.path.exists(p):
        raise HTTPException(404, 'Image not uploaded yet')
    return FileResponse(p, media_type='image/webp' if p.endswith('.webp') else 'image/jpeg', headers={'Cache-Control': 'private, max-age=86400'})


class Save(BaseModel):
    boxes: list = []
    tags: dict = {}
    fields: dict = {}
    seconds: float = 0


@app.post('/api/item/{item_id}')
def save(item_id: str, body: Save, u=Depends(user)):
    for b in body.boxes:   # boxes are [x1, y1, x2, y2] in original-image pixels, plus a class and optional extras
        if b.get('cls') not in ('pothole', 'ignore', 'blur') or len(b.get('xyxy', [])) != 4:
            raise HTTPException(400, 'Bad box')
    with db() as c:
        if not can_see(c, u, item_id):
            raise HTTPException(404, 'Not in your batch')
        it = c.execute('SELECT kind FROM items WHERE id=?', (item_id,)).fetchone()
        if it and it['kind'] == 'photo' and body.fields.get('answer') not in PHOTO_ANSWERS:
            raise HTTPException(400, 'Choose one of the answers')
        c.execute("""INSERT INTO annotations(item_id, user_id, boxes, tags, fields, saved_at, seconds) VALUES(?,?,?,?,?,?,?)
            ON CONFLICT(item_id, user_id) DO UPDATE SET boxes=excluded.boxes, tags=excluded.tags, fields=excluded.fields,
            saved_at=excluded.saved_at, seconds=annotations.seconds+excluded.seconds""",
                  (item_id, u['id'], json.dumps(body.boxes), json.dumps(body.tags), json.dumps(body.fields),
                   time.time(), min(body.seconds, 600)))
    return {'ok': True}


@app.get('/api/progress')
def progress(u=Depends(admin)):
    with db() as c:
        rows = c.execute("""SELECT s.username, s.name, i.wave, i.kind, COUNT(*) AS assigned, SUM(n.saved_at IS NOT NULL) AS done,
            SUM(a.overlap) AS overlap, ROUND(AVG(n.seconds), 1) AS avg_s, MAX(n.saved_at) AS last
            FROM assignments a JOIN users s ON s.id=a.user_id JOIN items i ON i.id=a.item_id
            LEFT JOIN annotations n ON n.item_id=a.item_id AND n.user_id=a.user_id
            GROUP BY s.username, i.wave, i.kind ORDER BY i.wave, s.username""").fetchall()
    return [dict(r) for r in rows]


def _iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy
    return ix * iy / u if u > 0 else 0.0


def _disagreement(a, b):
    """Reasons two annotators' labels of a frame differ: usable, road class, has pothole, unmatched boxes (IoU 0.5)."""
    why = []
    ta, tb = json.loads(a['tags'] or '{}'), json.loads(b['tags'] or '{}')
    if ta.get('usable', 'yes') != tb.get('usable', 'yes'):
        why.append('usable')
    if ta.get('road_class') != tb.get('road_class'):
        why.append('road class')
    pa = [x['xyxy'] for x in json.loads(a['boxes'] or '[]') if x.get('cls') == 'pothole']
    pb = [x['xyxy'] for x in json.loads(b['boxes'] or '[]') if x.get('cls') == 'pothole']
    if bool(pa) != bool(pb):
        why.append('has pothole')
    pairs = sorted(((_iou(x, y), i, j) for i, x in enumerate(pa) for j, y in enumerate(pb)), reverse=True)
    ua, ub = set(range(len(pa))), set(range(len(pb)))
    for v, i, j in pairs:
        if v >= 0.5 and i in ua and j in ub:
            ua.discard(i); ub.discard(j)
    if (ua or ub) and 'has pothole' not in why:
        why.append(f'boxes ({len(ua) + len(ub)} unmatched)')
    return why


@app.get('/api/review')
def review(wave: int = 1, u=Depends(admin)):
    """Every item of a wave for the admin: annotators who saved it, whether the admin has reviewed (saved) it, and,
    where two annotators saved it, the reasons their labels disagree. Ordered: disagreements first, then by id."""
    with db() as c:
        items = [r['id'] for r in c.execute('SELECT id FROM items WHERE wave=? ORDER BY id', (wave,))]
        ann = {}
        for r in c.execute("""SELECT n.item_id, s.username, s.role, n.boxes, n.tags FROM annotations n JOIN users s ON s.id=n.user_id
                JOIN items i ON i.id=n.item_id WHERE i.wave=?""", (wave,)):
            ann.setdefault(r['item_id'], []).append(r)
        bl = {r['item_id'] for r in c.execute("""SELECT DISTINCT n.item_id FROM annotations n JOIN items i ON i.id=n.item_id
                WHERE i.wave=? AND n.boxes LIKE '%"blur"%'""", (wave,))}
        nassign = dict(c.execute("""SELECT a.item_id, COUNT(*) FROM assignments a JOIN items i ON i.id=a.item_id
                WHERE i.wave=? GROUP BY a.item_id""", (wave,)).fetchall())
    out = []
    for iid in items:
        rs = ann.get(iid, [])
        labs = [r for r in rs if r['role'] != 'admin']
        why = _disagreement(labs[0], labs[1]) if len(labs) >= 2 else []
        out.append({'item_id': iid, 'assigned': nassign.get(iid, 0), 'labelled_by': [r['username'] for r in labs],
                    'reviewed': any(r['role'] == 'admin' for r in rs), 'disagree': why, 'blur': iid in bl})
    out.sort(key=lambda x: (not x['disagree'], x['item_id']))
    return out


@app.get('/api/export')
def export(u=Depends(admin)):
    """Every saved annotation, one JSON object per line (converted to COCO/YOLO offline by export_annotations.py)."""
    with db() as c:
        rows = c.execute("""SELECT n.item_id, i.kind, i.wave, i.width, i.height, s.username, a.overlap, n.boxes, n.tags,
            n.fields, n.saved_at, n.seconds FROM annotations n JOIN items i ON i.id=n.item_id JOIN users s ON s.id=n.user_id
            LEFT JOIN assignments a ON a.item_id=n.item_id AND a.user_id=n.user_id ORDER BY n.item_id, s.username""").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        for k in ('boxes', 'tags', 'fields'):
            d[k] = json.loads(d[k] or 'null')
        out.append(json.dumps(d))
    return PlainTextResponse('\n'.join(out) + '\n', media_type='application/x-ndjson')
