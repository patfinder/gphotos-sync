"""A small fake photos.google.com for end-to-end tests (see tests/e2e.py).
Two accounts by cookie (`/login?as=main|backup`), albums, a shared album
whose page uses different photo IDs, "Save photos", "Add to album", the info
panel and Trash. Env: MOCK_NO_SAVE, MOCK_COPY_VANISHES, MOCK_BACKUP_OUT,
MOCK_SLOW_VIDEO=<seconds> (video copies show up late on the backup album).
Usage: python fake_photos_site.py PORT"""
import http.server, json, os, sys, urllib.parse, html
from datetime import datetime, timedelta

ITEMS = []
TRANSFER = "_To Backup"
def add(i, name, kind, when, albums=()):
    ITEMS.append(dict(id="AF1Qip" + i.ljust(10, "x"), name=name, kind=kind, when=when, albums=list(albums)))
base = datetime(2026, 11, 18, 10, 0, 0)
for k in range(10):
    add(f"f{k}", f"IMG_F{k}.jpg", "Photo", base - timedelta(hours=11 * k), ["Trip"] if k % 3 == 0 else [])
add("n2", "VID_B.mp4", "Video", datetime(2026, 11, 5, 9, 5, 0))
add("n4", "IMG_D.jpg", "Photo", datetime(2026, 11, 2, 8, 0, 0), ["Family (shared)"])
add("b1", "IMG_B1.jpg", "Photo", datetime(2026, 11, 1, 9, 0, 0))   # burst: same second
add("b2", "IMG_B2.jpg", "Photo", datetime(2026, 11, 1, 9, 0, 0))
for k in range(12):   # o1, o2: older than since, already in the shared album
    add(f"o{k}", f"OLD_{k}.jpg", "Photo", datetime(2026, 10, 31, 23, 0) - timedelta(days=k),
        [TRANSFER] if k in (1, 2) else [])
BY_ID = {i["id"]: i for i in ITEMS}
# Shared-album pages show photos under other IDs than the timeline (as on the
# real site): AF1Qip<x> appears as AF1QipS<x>.
def alias(iid): return "AF1QipS" + iid[6:]
def unalias(x): return x if x in BY_ID else "AF1Qip" + x[7:]
# album id -> (title, owner, shared)
ALBUMS = {"AF1QipALBUMtrip": ("Trip", "main", False),
          "AF1QipSHAREfam": ("Family (shared)", "other", True),
          "AF1QipSHAREtransfer": (TRANSFER, "main", True),
          "AF1QipALBUMfrom": ("From main", "backup", False)}
VISIBLE = {"main": ["AF1QipALBUMtrip", "AF1QipSHAREfam", "AF1QipSHAREtransfer"],
           "backup": ["AF1QipALBUMfrom", "AF1QipSHAREtransfer"]}
DELETED, SAVED, COPIES = set(), set(), []
COPIED_AT = {}   # COPIES: main ids copied into "From main"
ADD_LOG = []

def label(i):
    w = i["when"]
    return f"{i['kind']} - Landscape - {w:%b} {w.day}, {w.year}, {w.strftime('%I:%M:%S').lstrip('0')} {w:%p}"

def members(aid):
    title = ALBUMS[aid][0]
    if aid == "AF1QipALBUMfrom":
        ids = [m for m in COPIES if not (os.environ.get("MOCK_COPY_VANISHES") and m in DELETED)]
        slow = float(os.environ.get("MOCK_SLOW_VIDEO", "0"))
        import time as _t
        ids = [m for m in ids if not (slow and BY_ID[m]["kind"] == "Video" and _t.time() - COPIED_AT.get(m, 0) < slow)]
        return [BY_ID[m] for m in ids]
    return [i for i in ITEMS if title in i["albums"] and i["id"] not in DELETED]

SELGRID = """<html><head><title>%s</title></head><body>
<div id=bar>%s<button aria-label="Add to album" id=addbtn style="display:none" onclick="show('amenu')">add</button></div>
<div id=amenu role=menu style="display:none"><div role=menuitem onclick="hide('amenu');show('pick')">Album</div></div>
<div id=g></div>
<div id=pick role=dialog style="display:none"><ul role=listbox>%s</ul></div>
<script>
const T=%s; let off=0; const W=6; const SEL=new Set();
function show(x){document.getElementById(x).style.display='block'} function hide(x){document.getElementById(x).style.display='none'}
function r(){document.getElementById('g').innerHTML=T.slice(off,off+W).map(t=>
 `<div class=tile><a href="${t[0]}"><div aria-label="${t[1]}">tile</div></a><div role=checkbox aria-label="${t[1]}" aria-checked="${SEL.has(t[2])}" data-id="${t[2]}" onclick="tog(this)" style="width:20px;height:20px;background:#ccc"></div></div>`).join('');
 document.getElementById('addbtn').style.display = SEL.size ? 'inline' : 'none'}
function tog(e){const id=e.dataset.id; SEL.has(id)?SEL.delete(id):SEL.add(id); r()}
async function saveSel(){const ids=SEL.size?[...SEL]:T.map(t=>t[2]); for(const id of ids) await fetch('/save/'+id); SEL.clear(); r()}
async function addSel(album){for(const id of SEL) await fetch('/add?item='+id+'&album='+encodeURIComponent(album)); SEL.clear(); hide('pick'); r()}
addEventListener('wheel',e=>{if(e.deltaY>0){off=Math.min(off+3,Math.max(0,T.length-W)); r()}});
setTimeout(r, 1500)</script></body></html>"""

GRID = """<html><head><title>%s</title></head><body><div id=g></div><script>
const T=%s; let off=0; const W=6;
function r(){document.getElementById('g').innerHTML=T.slice(off,off+W).map(t=>
 `<a href="${t[0]}"><div aria-label="${t[1]}">tile</div></a>`).join('')}
addEventListener('wheel',e=>{if(e.deltaY>0){off=Math.min(off+3,Math.max(0,T.length-W)); r()}});
setTimeout(r, 1500)</script></body></html>"""

def viewer(i, acct, shared_ctx):
    own = [ALBUMS[a][0] for a in VISIBLE[acct] if ALBUMS[a][1] == acct]
    buttons = []
    if acct == "main":
        buttons.append("""<button aria-label="Move to trash" onclick="show('dlg')">trash</button>""")
    if False:
        buttons.append(f"""<button aria-label="Save to library" onclick="fetch('/save/{i['id']}').then(()=>this.remove())">save</button>""")
    buttons.append("""<button aria-label="More options" onclick="show('menu')">more</button>""")
    alb = ""
    if acct == "main" and i["albums"]:
        alb = "<div>Albums</div>" + "".join(
            f"<div>{html.escape(a)}</div>" + ("<div>1 item &nbsp;·&nbsp; Shared &nbsp;·&nbsp; Jun 22, 2016&thinsp;–&thinsp;Nov 1, 2026</div>" if any(v[0] == a and v[2] for v in ALBUMS.values()) else "")
            for a in i["albums"])
    picker = "".join(f"""<li role=option aria-label="{html.escape(t)} · 3 items · Shared" onclick="fetch('/add?item={i['id']}&album={urllib.parse.quote(t)}').then(()=>hide('pick'))"><span>{html.escape(t)}</span></li>"""
                     for t in own)
    return f"""<html><body>
<div id=viewer>{''.join(buttons)}</div>
<div id=menu role=menu style="display:none"><div role=menuitem onclick="hide('menu')">Download</div><div role=menuitem onclick="hide('menu');show('pick')">Add to album</div></div>
<div id=pick role=dialog style="display:none"><ul role=listbox><li role=option aria-label="New album">New album</li>{picker}</ul></div>
<div id=info style="display:none">{alb}<div>Details</div><div>{i['when']:%b} {i['when'].day}, {i['when'].year}</div><div>{i['name']}</div></div>
<div id=dlg role=dialog style="display:none"><p>Move to trash?</p><button>Cancel</button><button onclick="fetch('/del/{i['id']}').then(()=>hide('dlg'))">Move to trash</button></div>
<script>function show(x){{document.getElementById(x).style.display='block'}} function hide(x){{document.getElementById(x).style.display='none'}}
document.addEventListener('keydown',e=>{{
 if(e.key==='i'){{let s=document.getElementById('info').style;s.display=s.display==='none'?'block':'none'}}
 if(e.key==='Escape'){{hide('menu');hide('pick')}}
 if(e.key==='D'&&e.shiftKey){{let a=document.createElement('a');a.href='/file/{i['id']}';a.download='';document.body.appendChild(a);a.click()}}
}})</script></body></html>"""

class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, body, ctype="text/html; charset=utf-8", extra=()):
        b = body if isinstance(body, bytes) else body.encode()
        self.send_response(200); self.send_header("Content-Type", ctype)
        for k, v in extra: self.send_header(k, v)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def redirect(self, where, extra=()):
        self.send_response(302); self.send_header("Location", where)
        for k, v in extra: self.send_header(k, v)
        self.end_headers()
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); p = u.path; q = urllib.parse.parse_qs(u.query)
        cookies = dict(c.strip().split("=", 1) for c in (self.headers.get("Cookie") or "").split(";") if "=" in c)
        acct = cookies.get("acct")
        if acct == "backup" and os.environ.get("MOCK_BACKUP_OUT"):
            acct = None
        if p == "/login":
            return self.redirect("/", [("Set-Cookie", f"acct={q['as'][0]}; Path=/; Max-Age=99999999")])
        if p == "/about":
            return self.send("<html><body>Sign in</body></html>")
        if not acct:
            return self.redirect("/about")
        if p.startswith("/del/"):
            x = unalias(p[5:]); DELETED.add(x); print("DELETED", BY_ID[x]["name"], flush=True); return self.send("ok")
        if p.startswith("/save/"):
            x = unalias(p[6:]); SAVED.add(x); print("SAVED", BY_ID[x]["name"], flush=True); return self.send("ok")
        if p == "/add":
            iid, title = unalias(q["item"][0]), q["album"][0]
            ADD_LOG.append((acct, iid, title))
            if acct == "main":
                if title not in BY_ID[iid]["albums"]:
                    BY_ID[iid]["albums"].append(title)
            elif title == "From main" and iid in SAVED and iid not in COPIES:
                COPIES.append(iid); COPIED_AT[iid] = __import__("time").time()
            print("ADD", acct, BY_ID[iid]["name"], "->", title, flush=True)
            return self.send("ok")
        if p.startswith("/file/"):
            i = BY_ID[unalias(p[6:])]
            return self.send(f"bytes of {i['id']}".encode(), "application/octet-stream",
                             [("Content-Disposition", f'attachment; filename="{i["name"]}"')])
        if "/photo/" in p:
            i = BY_ID[unalias(p.rsplit("/photo/", 1)[1])]
            return self.send(viewer(i, acct, p.startswith("/share/")))
        if p in ("/albums", "/sharing"):
            want_shared = p == "/sharing"
            links = "".join(
                f'<a href="./{"share" if ALBUMS[a][2] else "album"}/{a}{"?key=k" if ALBUMS[a][2] else ""}">x</a>'
                for a in VISIBLE[acct] if ALBUMS[a][2] == want_shared or (ALBUMS[a][1] == acct and not want_shared))
            return self.send(f"<html><body>{links}</body></html>")
        for prefix in ("/album/", "/share/"):
            if p.startswith(prefix):
                aid = p[len(prefix):].strip("/")
                if aid not in VISIBLE[acct]:
                    return self.send("<html><body>no access</body></html>")
                kind = prefix.strip("/")
                show = (lambda x: alias(x)) if kind == "share" else (lambda x: x)
                tiles = [[f"/{kind}/{aid}/photo/{show(i['id'])}" + ("?key=k" if kind == "share" else ""), label(i), show(i["id"])]
                         for i in members(aid)]
                if acct == "backup" and kind == "share":
                    save = "" if os.environ.get("MOCK_NO_SAVE") else '<button aria-label="Save photos" onclick="saveSel()">save</button>'
                    own = [ALBUMS[a][0] for a in VISIBLE[acct] if ALBUMS[a][1] == acct]
                    opts = "".join(f'<li role=option aria-label="{html.escape(t)} · 3 items" onclick="addSel(\'{t}\')"><span>{html.escape(t)}</span></li>' for t in own)
                    return self.send(SELGRID % (ALBUMS[aid][0] + " - Google Photos", save, opts, json.dumps(tiles)))
                return self.send(GRID % (ALBUMS[aid][0] + " - Google Photos", json.dumps(tiles)))
        if p == "/":
            lib = [i for i in ITEMS if i["id"] not in DELETED] if acct == "main" else [BY_ID[m] for m in COPIES]
            return self.send(GRID % ("Photos - Google Photos", json.dumps([[f"/photo/{i['id']}", label(i)] for i in lib])))
        self.send("<html><body>?</body></html>")

srv = http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H)
try: srv.serve_forever()
except KeyboardInterrupt: pass
