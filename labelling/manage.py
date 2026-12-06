"""Admin commands for the labelling service (run on the server as the service user, with the same environment):
  python3 manage.py adduser <username> "<Full Name>" [annotator|admin]   creates the account and prints a new password once
  python3 manage.py resetpw <username>                                   prints a new password once
  python3 manage.py import <items.jsonl>                                 adds/updates items and assignments (keeps annotations)
  python3 manage.py reassign <from_username> <to_username> [wave]        moves unsaved items to another annotator
  python3 manage.py stats
Each line of items.jsonl: {"id", "kind", "wave", "image", "width", "height", "prelabels": [...], "meta": {...},
"assign": [{"user": "<username>", "ord": n, "overlap": 0|1}, ...]}"""
import json, secrets, string, sys

from app import db, hash_pw


def newpw():
    a = string.ascii_letters + string.digits
    return '-'.join(''.join(secrets.choice(a) for _ in range(4)) for _ in range(3))


def adduser(username, name, role='annotator'):
    pw = newpw()
    with db() as c:
        c.execute('INSERT INTO users(username, name, pw, role) VALUES(?,?,?,?)', (username.lower(), name, hash_pw(pw), role))
    print(f'{username}  {pw}')


def resetpw(username):
    pw = newpw()
    with db() as c:
        n = c.execute('UPDATE users SET pw=? WHERE username=?', (hash_pw(pw), username.lower())).rowcount
    print(f'{username}  {pw}' if n else 'no such user')


def do_import(path):
    with db() as c:
        uid = {r['username']: r['id'] for r in c.execute('SELECT id, username FROM users')}
        n = a = 0
        for line in open(path):
            d = json.loads(line)
            c.execute("""INSERT INTO items(id, kind, wave, image, width, height, prelabels, meta) VALUES(?,?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET kind=excluded.kind, wave=excluded.wave, image=excluded.image, width=excluded.width,
                height=excluded.height, prelabels=excluded.prelabels, meta=excluded.meta""",
                      (d['id'], d['kind'], d['wave'], d['image'], d['width'], d['height'], json.dumps(d.get('prelabels', [])),
                       json.dumps(d.get('meta', {}))))
            n += 1
            for s in d.get('assign', []):
                if s['user'] not in uid:
                    sys.exit(f"unknown user {s['user']}: create the accounts first")
                c.execute('INSERT OR IGNORE INTO assignments(item_id, user_id, ord, overlap) VALUES(?,?,?,?)',
                          (d['id'], uid[s['user']], s['ord'], s.get('overlap', 0)))
                a += 1
    print(f'{n} items, {a} assignments imported')


def reassign(src, dst, wave=None):
    with db() as c:
        u = {r['username']: r['id'] for r in c.execute('SELECT id, username FROM users')}
        q = """UPDATE OR IGNORE assignments SET user_id=? WHERE user_id=? AND item_id NOT IN
               (SELECT item_id FROM annotations WHERE user_id=?)"""
        args = [u[dst], u[src], u[src]]
        if wave:
            q += ' AND item_id IN (SELECT id FROM items WHERE wave=?)'
            args.append(int(wave))
        print(c.execute(q, args).rowcount, 'items moved')


def stats():
    with db() as c:
        for r in c.execute("""SELECT s.username, s.role, COUNT(a.item_id) AS assigned,
                (SELECT COUNT(*) FROM annotations n WHERE n.user_id=s.id) AS saved FROM users s
                LEFT JOIN assignments a ON a.user_id=s.id GROUP BY s.id"""):
            print(dict(r))
        print('items', c.execute('SELECT COUNT(*) FROM items').fetchone()[0])


if __name__ == '__main__':
    cmd, args = sys.argv[1], sys.argv[2:]
    {'adduser': adduser, 'resetpw': resetpw, 'import': do_import, 'reassign': reassign, 'stats': stats}[cmd](*args)
