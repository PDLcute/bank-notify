#!/usr/bin/env python3
"""
Server nhận thông báo biến động số dư từ điện thoại và đẩy lên Chrome.
Chỉ dùng thư viện chuẩn của Python 3.8+, không cần pip install.

    python server.py                  # cổng 8787, tự sinh mã bí mật
    python server.py --port 9000 --token abc123

Sau đó mở Chrome:  http://localhost:8787
"""
import argparse, json, webbrowser, os, queue, secrets, socket, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

HERE = os.path.dirname(os.path.abspath(__file__))
HISTORY_FILE = os.path.join(HERE, "history.jsonl")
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


class Handler(BaseHTTPRequestHandler):
    token = ""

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

    def do_GET(self):
        path = self.path.split("?")[0]
        # Trang web và lịch sử chỉ mở được từ chính máy tính này
        if not self.is_local():
            return self.send(403, '{"error":"chỉ truy cập từ localhost"}')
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
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--open", action="store_true", help="tự mở Chrome/trình duyệt")
    ap.add_argument("--token", default=os.environ.get("BANK_NOTIFY_TOKEN"))
    a = ap.parse_args()

    token_file = os.path.join(HERE, "token.txt")
    if not a.token:
        if os.path.exists(token_file):
            a.token = open(token_file, encoding="utf-8").read().strip()
        else:
            a.token = secrets.token_hex(8)
            with open(token_file, "w", encoding="utf-8") as f:
                f.write(a.token)
    Handler.token = a.token

    load_history()
    srv = ThreadingHTTPServer(("0.0.0.0", a.port), Handler)
    srv.daemon_threads = True
    print("=" * 56)
    print(f"  Nhập vào app trên điện thoại:")
    print(f"     Địa chỉ : http://{lan_ip()}:{a.port}")
    print(f"     Mã bí mật: {a.token}")
    print(f"  Mở Chrome trên máy này: http://localhost:{a.port}")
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
