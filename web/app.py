from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from pathlib import Path
from datetime import datetime, timezone, timedelta
import json, sqlite3, threading, time

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
DB = PROJECT / "data" / "pangid.db"
MODEL = "qwen2.5:1.5b"
OLLAMA = "http://127.0.0.1:11434/api/chat"
LIMIT = 20
WINDOW = 60
hits = {}
lock = threading.Lock()

def jakarta_now():
    return datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds")

def db_init():
    DB.parent.mkdir(exist_ok=True)
    with sqlite3.connect(DB) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mode TEXT NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL,
            created_at TEXT NOT NULL)""")
        con.execute("CREATE INDEX IF NOT EXISTS idx_messages_mode_id ON messages(mode,id)")

def ollama_online():
    try:
        with urlopen("http://127.0.0.1:11434/api/tags", timeout=1.5) as r:
            return r.status == 200
    except Exception:
        return False

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / "static"), **kwargs)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:")
        super().end_headers()

    def send_json(self, code, data):
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/api/status":
            self.send_json(200, {"name":"PANGID","model":MODEL,"ollama":ollama_online(),"time":jakarta_now()})
            return
        if self.path == "/api/history":
            mode = self.headers.get("X-PANGID-Mode", "mentor")
            if mode not in ("mentor","chat","ml"):
                self.send_json(400, {"error":"Mode tidak valid"}); return
            with sqlite3.connect(DB) as con:
                rows = con.execute("SELECT role,content,created_at FROM messages WHERE mode=? ORDER BY id DESC LIMIT 60",(mode,)).fetchall()
            self.send_json(200, {"messages":[{"role":r,"content":c,"time":t} for r,c,t in reversed(rows)]})
            return
        return super().do_GET()

    def do_POST(self):
        if self.path != "/api/chat":
            self.send_json(404, {"error":"Endpoint tidak ditemukan"}); return
        ip = self.client_address[0]
        now = time.time()
        with lock:
            recent = [t for t in hits.get(ip,[]) if now-t < WINDOW]
            if len(recent) >= LIMIT:
                self.send_json(429, {"error":"Terlalu banyak permintaan. Coba lagi sebentar."}); return
            recent.append(now); hits[ip] = recent
        try:
            length = int(self.headers.get("Content-Length","0"))
            if length < 2 or length > 50000:
                self.send_json(413, {"error":"Ukuran pesan tidak valid"}); return
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(body,dict): raise ValueError()
            mode = body.get("mode","mentor")
            message = body.get("message","")
            if mode not in ("mentor","chat","ml") or not isinstance(message,str) or not message.strip() or len(message)>5000:
                self.send_json(400, {"error":"Pesan atau mode tidak valid"}); return
        except Exception:
            self.send_json(400, {"error":"Format permintaan tidak valid"}); return

        system = {
          "mentor":"Kamu PANGID, dosen/mentor Informatika yang sabar. Ajarkan bertahap dari dasar, beri contoh, jangan langsung membocorkan jawaban tugas; gunakan petunjuk dan cek pemahaman. Jawab dalam Bahasa Indonesia.",
          "chat":"Kamu PANGID, teman ngobrol yang ramah, santai, jujur, dan suportif. Jawab dalam Bahasa Indonesia.",
          "ml":"Kamu PANGID, analis Mobile Legends. Bantu analisis draft, role, counter, build, emblem, laning, team fight, dan makro. Jika data patch terbaru tidak tersedia, katakan terus terang. Jawab dalam Bahasa Indonesia."
        }[mode]
        with sqlite3.connect(DB) as con:
            history = con.execute("SELECT role,content FROM messages WHERE mode=? ORDER BY id DESC LIMIT 12",(mode,)).fetchall()
        messages = [{"role":"system","content":system}]
        messages.extend({"role":r,"content":c} for r,c in reversed(history))
        messages.append({"role":"user","content":message.strip()})
        try:
            payload = json.dumps({"model":MODEL,"messages":messages,"stream":False},ensure_ascii=False).encode()
            req = Request(OLLAMA,data=payload,headers={"Content-Type":"application/json"})
            with urlopen(req,timeout=180) as resp:
                result = json.loads(resp.read().decode())
            answer = result.get("message",{}).get("content","").strip()
            if not answer: raise RuntimeError()
        except (URLError,HTTPError,TimeoutError,RuntimeError,ValueError):
            self.send_json(503, {"error":"PANGID belum mendapat jawaban. Pastikan Ollama aktif dan model tersedia."}); return
        stamp = jakarta_now()
        with sqlite3.connect(DB) as con:
            con.executemany("INSERT INTO messages(mode,role,content,created_at) VALUES(?,?,?,?)",
                [(mode,"user",message.strip(),stamp),(mode,"assistant",answer,stamp)])
        self.send_json(200, {"answer":answer,"time":stamp})

    def log_message(self, fmt, *args):
        print("[PANGID]", fmt % args)

if __name__ == "__main__":
    db_init()
    server = ThreadingHTTPServer(("127.0.0.1",8000),Handler)
    server.daemon_threads = True
    print("\n PANGID // MATRIX CYBER")
    print(" Server: http://127.0.0.1:8000")
    print(" Model :",MODEL)
    print(" Tekan Ctrl+C untuk berhenti\n")
    try: server.serve_forever()
    except KeyboardInterrupt: print("\nPANGID dihentikan.")
    finally: server.server_close()
