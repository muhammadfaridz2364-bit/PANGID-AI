
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sqlite3
import json
import urllib.request
import urllib.error
import threading
import webbrowser

HOST = "127.0.0.1"
PORT = 8000
MODEL = "qwen2.5:1.5b"
OLLAMA = "http://127.0.0.1:11434"

BASE = Path(__file__).resolve().parent
DB = BASE / "pangid.db"
LOCK = threading.Lock()

HTML = r"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>PANGID AI</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#080c0a;color:#e5f2e9;
font-family:Segoe UI,Arial,sans-serif}
.app{display:flex;min-height:100vh}
aside{width:230px;background:#0b120e;border-right:1px solid #203529;padding:25px}
.logo{color:#55f59a;font-size:25px;font-weight:bold}
nav{margin-top:45px;color:#a5b8aa;line-height:3}
main{flex:1;padding:35px;max-width:1100px;margin:auto;width:100%}
h1{color:#55f59a}
.card{background:#101a13;border:1px solid #254532;
border-radius:12px;padding:20px;margin-bottom:18px}
#chat{height:55vh;overflow:auto}
.msg{padding:12px;margin:10px 0;border-radius:9px;
white-space:pre-wrap;overflow-wrap:anywhere}
.user{background:#173923}
.ai{background:#0b120e;border:1px solid #254532}
textarea{width:100%;background:#080c0a;color:white;
border:1px solid #31543d;border-radius:9px;padding:14px}
button{background:#153d27;color:#55f59a;border:1px solid #55f59a;
padding:13px 22px;border-radius:8px;cursor:pointer;margin-top:10px}
.status{color:#55f59a;font-size:12px}
@media(max-width:700px){aside{display:none}main{padding:15px}}
</style>
</head>
<body>
<div class="app">
<aside>
<div class="logo">⌬ PANGID AI</div>
<nav>
<div>⌂ Dashboard</div>
<div>◈ AI Assistant</div>
<div>▤ Learning Center</div>
<div>⌘ Coding Lab</div>
<div>▧ Document Tutor</div>
</nav>
<p class="status">● LOCAL SYSTEM</p>
</aside>
<main>
<h1>Selamat datang kembali.</h1>
<p>Personal Learning Intelligence</p>
<div class="card">
<b>STATUS SISTEM</b>
<p id="status">Memeriksa Ollama...</p>
</div>
<div class="card">
<h3>AI Assistant</h3>
<div id="chat"></div>
<textarea id="message" rows="3"
placeholder="Tulis pesan kepada PANGID AI..."></textarea>
<button onclick="send()">Kirim ➤</button>
</div>
<p class="status">PANGID AI • OFFLINE-FIRST • FOUNDATION 0.1</p>
</main>
</div>
<script>
async function check(){
try{
let r=await fetch('/api/status');
let d=await r.json();
document.getElementById('status').textContent=
d.ollama?'Ollama aktif - '+d.model:'Ollama belum aktif';
}catch(e){
document.getElementById('status').textContent='Server aktif';
}
}
function add(role,text){
let box=document.getElementById('chat');
let div=document.createElement('div');
div.className='msg '+role;
div.textContent=(role==='user'?'KAMU: ':'PANGID AI: ')+text;
box.appendChild(div);
box.scrollTop=box.scrollHeight;
}
async function send(){
let input=document.getElementById('message');
let text=input.value.trim();
if(!text)return;
input.value='';
add('user',text);
try{
let r=await fetch('/api/chat',{
method:'POST',
headers:{'Content-Type':'application/json'},
body:JSON.stringify({message:text})
});
let d=await r.json();
add('ai',d.answer||d.error||'Tidak ada jawaban');
}catch(e){add('ai','Koneksi server gagal.');}
}
document.getElementById('message').addEventListener('keydown',e=>{
if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();send();}
});
check();
</script>
</body>
</html>"""

def init_db():
    with sqlite3.connect(DB) as con:
        con.execute("""
        CREATE TABLE IF NOT EXISTS messages(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """)
        con.commit()

def ask_ai(message):
    body=json.dumps({
        "model":MODEL,
        "messages":[{"role":"user","content":message}],
        "stream":False
    }).encode()

    req=urllib.request.Request(
        OLLAMA+"/api/chat",
        data=body,
        headers={"Content-Type":"application/json"}
    )

    try:
        with urllib.request.urlopen(req,timeout=120) as response:
            data=json.loads(response.read())
        return data["message"]["content"]
    except urllib.error.HTTPError as e:
        if e.code==404:
            return "Model belum tersedia. Periksa instalasi Ollama."
        return f"Ollama error HTTP {e.code}"
    except Exception:
        return "Ollama tidak aktif. Jalankan Ollama terlebih dahulu."

class Server(BaseHTTPRequestHandler):

    def send_json(self,data):
        raw=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(raw)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path=="/":
            raw=HTML.encode()
            self.send_response(200)
            self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Content-Length",str(len(raw)))
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("X-Frame-Options","DENY")
            self.end_headers()
            self.wfile.write(raw)

        elif self.path=="/api/status":
            try:
                with urllib.request.urlopen(
                    OLLAMA+"/api/tags",timeout=2
                ) as r:
                    data=json.loads(r.read())
                active=True
            except Exception:
                active=False
            self.send_json({
                "app":"PANGID AI",
                "ollama":active,
                "model":MODEL
            })
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path!="/api/chat":
            self.send_error(404)
            return

        try:
            length=int(self.headers.get("Content-Length","0"))
            if length<1 or length>20000:
                self.send_error(413)
                return

            data=json.loads(self.rfile.read(length))
            message=data.get("message","")

            if not isinstance(message,str) or not message.strip():
                self.send_error(400)
                return

            message=message.strip()
            if len(message)>8000:
                self.send_error(413)
                return

            with LOCK,sqlite3.connect(DB) as con:
                con.execute(
                    "INSERT INTO messages(role,content) VALUES(?,?)",
                    ("user",message)
                )
                con.commit()

            answer=ask_ai(message)

            with LOCK,sqlite3.connect(DB) as con:
                con.execute(
                    "INSERT INTO messages(role,content) VALUES(?,?)",
                    ("assistant",answer)
                )
                con.commit()

            self.send_json({"answer":answer})

        except Exception:
            self.send_json({"error":"Permintaan tidak valid."})

    def log_message(self,format,*args):
        print("[PANGID]",format%args)

def main():
    init_db()
    server=ThreadingHTTPServer((HOST,PORT),Server)
    print("="*45)
    print(" PANGID AI FOUNDATION 0.1")
    print(" http://127.0.0.1:8000")
    print(" Model:",MODEL)
    print(" Tekan CTRL+C untuk berhenti")
    print("="*45)

    threading.Timer(
        1.0,
        lambda:webbrowser.open("http://127.0.0.1:8000")
    ).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nPANGID AI dihentikan.")
    finally:
        server.server_close()

if __name__=="__main__":
    main()
