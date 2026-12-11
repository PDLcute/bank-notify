#!/usr/bin/env python3
"""
Server nhận thông báo biến động số dư từ điện thoại và đẩy lên Chrome.
Chỉ dùng thư viện chuẩn của Python 3.8+, không cần pip install.

    python server.py                  # cổng 8787, tự sinh mã bí mật
    python server.py --port 9000 --token abc123

Sau đó mở Chrome:  http://localhost:8787
"""
import argparse, hmac, hashlib, json, webbrowser, os, queue, secrets, socket, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

HERE = os.path.dirname(os.path.abspath(__file__))
# Thư mục lưu dữ liệu (lịch sử, mã bí mật). Trên NAS/Docker đặt DATA_DIR=/data
DATA_DIR = os.environ.get("DATA_DIR") or HERE
os.makedirs(DATA_DIR, exist_ok=True)
HISTORY_FILE = os.path.join(DATA_DIR, "history.jsonl")
MAX_HISTORY = 500

clients = set()           # các tab Chrome đang mở (mỗi tab 1 queue)
clients_lock = threading.Lock()
history = []
seq = 0


def load_history():
    global seq
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, encoding="utf-8") as f:
            for line in f:
                try:
                    history.append(json.loads(line))
                except ValueError:
                    pass
    del history[:-MAX_HISTORY]
    seq = max([h.get("id", 0) for h in history] + [0])


def add_event(ev):
    global seq
    with clients_lock:
        seq += 1
        ev["id"] = seq
        ev["receivedAt"] = int(time.time() * 1000)
        history.append(ev)
        del history[:-MAX_HISTORY]
        with open(HISTORY_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")
        for q in list(clients):
            q.put(ev)


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


LOGIN_PAGE = """<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Đăng nhập</title>
<style>body{font:16px system-ui,sans-serif;display:grid;place-items:center;height:100vh;margin:0;background:#f5f6f8}
form{background:#fff;padding:28px;border-radius:12px;box-shadow:0 2px 12px #0001;display:grid;gap:12px;width:280px}
input,button{font:inherit;padding:9px 12px;border-radius:8px;border:1px solid #d1d5db}button{background:#0a7d3c;color:#fff;border:0;cursor:pointer}
.err{color:#c0262d;font-size:14px}</style></head><body>
<form method="post" action="/login"><b>Biến động số dư</b>%s
<input type="password" name="password" placeholder="Mật khẩu xem" autofocus required>
<button>Đăng nhập</button></form></body></html>"""


class Handler(BaseHTTPRequestHandler):
    token = ""
    view_password = ""   # đặt mật khẩu -> xem được từ máy khác (NAS); để trống -> chỉ localhost
    cookie_value = ""

    def log_message(self, fmt, *args):
        pass  # tắt log mặc định cho gọn

    def send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    PROXY_HEADERS = ("X-Forwarded-For", "Forwarded", "X-Real-IP", "Cf-Connecting-Ip", "X-Original-Host")

    def is_local(self):
        # Qua ngrok/tunnel, yêu cầu tới từ 127.0.0.1 nhưng có header chuyển tiếp -> coi là từ Internet
        if any(self.headers.get(h) for h in self.PROXY_HEADERS):
            return False
        return self.client_address[0] in ("127.0.0.1", "::1", "::ffff:127.0.0.1")

    def client_ip(self):
        fwd = self.headers.get("X-Forwarded-For") or self.headers.get("Cf-Connecting-Ip")
        return fwd.split(",")[0].strip() if fwd else self.client_address[0]

    def logged_in(self):
        if not self.view_password:
            return False
        for part in self.headers.get("Cookie", "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == "bn_session" and hmac.compare_digest(v, self.cookie_value):
                return True
        return False

    def redirect(self, to, cookie=None):
        self.send_response(303)
        self.send_header("Location", to)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/login":
            if not self.view_password:
                return self.send(403, "Chưa đặt mật khẩu xem (VIEW_PASSWORD)", "text/plain; charset=utf-8")
            err = '<div class="err">Sai mật khẩu</div>' if "err" in self.path else ""
            return self.send(200, LOGIN_PAGE % err, "text/html; charset=utf-8")
        # Trang web và lịch sử: mở từ chính máy chạy server, hoặc đã đăng nhập bằng mật khẩu
        if not (self.is_local() or self.logged_in()):
            if self.view_password and path == "/":
                return self.redirect("/login")
            return self.send(403, '{"error":"cần đăng nhập"}')
        if path == "/":
            with open(os.path.join(HERE, "index.html"), "rb") as f:
                return self.send(200, f.read(), "text/html; charset=utf-8")
        if path == "/api/history":
            return self.send(200, json.dumps(history[-200:], ensure_ascii=False))
        if path == "/events":
            return self.stream()
        self.send(404, '{"error":"not found"}')

    def stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        q = queue.Queue()
        with clients_lock:
            clients.add(q)
        try:
            while True:
                try:
                    ev = q.get(timeout=15)
                    msg = "data: " + json.dumps(ev, ensure_ascii=False) + "\n\n"
                except queue.Empty:
                    msg = ": ping\n\n"  # giữ kết nối
                self.wfile.write(msg.encode("utf-8"))
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            with clients_lock:
                clients.discard(q)

    def do_POST(self):
        if self.path.split("?")[0] == "/login" and self.view_password:
            n = int(self.headers.get("Content-Length", "0"))
            from urllib.parse import parse_qs
            pw = parse_qs(self.rfile.read(min(n, 2000)).decode("utf-8")).get("password", [""])[0]
            if not hmac.compare_digest(pw.encode(), self.view_password.encode()):
                print(f"[!] Sai mật khẩu xem từ {self.client_ip()}")
                time.sleep(1)  # làm chậm dò mật khẩu
                return self.redirect("/login?err=1")
            secure = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
            return self.redirect("/", f"bn_session={self.cookie_value}; Path=/; HttpOnly; SameSite=Lax; Max-Age=31536000{secure}")
        if self.path.split("?")[0] != "/api/notify":
            return self.send(404, '{"error":"not found"}')
        if not secrets.compare_digest(self.headers.get("X-Token", ""), self.token):
            print(f"[!] Sai mã bí mật từ {self.client_ip()}")
            return self.send(401, '{"error":"bad token"}')
        try:
            n = int(self.headers.get("Content-Length", "0"))
            ev = json.loads(self.rfile.read(min(n, 100_000)).decode("utf-8"))
            if not isinstance(ev, dict):
                raise ValueError
        except ValueError:
            return self.send(400, '{"error":"bad json"}')
        ev["from"] = self.client_ip()
        add_event(ev)
        amt = ev.get("amount")
        print(f"[+] {ev.get('app')}: {amt:+,} VND" if isinstance(amt, (int, float)) else f"[+] {ev.get('app')}: {ev.get('title')}")
        self.send(200, '{"ok":true}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8787)))
    ap.add_argument("--view-password", default=os.environ.get("VIEW_PASSWORD", ""),
                    help="mật khẩu để xem trang từ máy khác (dùng khi chạy trên NAS)")
    ap.add_argument("--open", action="store_true", help="tự mở Chrome/trình duyệt")
    ap.add_argument("--token", default=os.environ.get("BANK_NOTIFY_TOKEN"))
    a = ap.parse_args()

    token_file = os.path.join(DATA_DIR, "token.txt")
    if not a.token:
        if os.path.exists(token_file):
            a.token = open(token_file, encoding="utf-8").read().strip()
        else:
            a.token = secrets.token_hex(8)
            with open(token_file, "w", encoding="utf-8") as f:
                f.write(a.token)
    Handler.token = a.token
    Handler.view_password = a.view_password
    if a.view_password:
        secret_file = os.path.join(DATA_DIR, "secret.key")
        if not os.path.exists(secret_file):
            with open(secret_file, "w") as f:
                f.write(secrets.token_hex(32))
        secret = open(secret_file).read().strip().encode()
        Handler.cookie_value = hmac.new(secret, a.view_password.encode(), hashlib.sha256).hexdigest()

    public_url = os.environ.get("PUBLIC_URL", "").strip().rstrip("/")
    if "ten-cua-ban" in public_url:
        public_url = ""
    if a.view_password in ("doi-mat-khau-nay", "change-me"):
        raise SystemExit("Hãy đổi VIEW_PASSWORD trong docker-compose.yml trước khi chạy.")
    in_docker = os.path.exists("/.dockerenv")
    host = "<IP-cua-NAS>" if in_docker else lan_ip()

    load_history()
    srv = ThreadingHTTPServer(("0.0.0.0", a.port), Handler)
    srv.daemon_threads = True
    print("=" * 56)
    print("  Nhập vào app trên điện thoại:")
    print(f"     Địa chỉ : http://{host}:{a.port}")
    print(f"     Mã bí mật: {a.token}")
    if not in_docker:
        print(f"  Mở Chrome trên máy này: http://localhost:{a.port}")
    if a.view_password:
        print(f"  Máy khác trong mạng: http://{host}:{a.port} (đăng nhập bằng mật khẩu xem)")
    if public_url:
        print("  ---- Dùng ở mọi nơi (khác mạng, 4G) ----")
        print(f"     Địa chỉ cho điện thoại : {public_url}")
        print(f"     Trang xem trên Chrome  : {public_url}  (đăng nhập bằng mật khẩu xem)")
    print(f"  Dữ liệu lưu tại: {DATA_DIR}")
    print("=" * 56)
    if len(a.token) < 12:
        print("  (!) Mã bí mật ngắn. Nếu dùng qua Internet (ngrok), hãy xoá token.txt")
        print("      rồi chạy lại để tạo mã dài hơn, và nhập mã mới vào điện thoại.")
    if a.open:
        threading.Timer(1, webbrowser.open, [f"http://localhost:{a.port}"]).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nĐã dừng.")


if __name__ == "__main__":
    main()
