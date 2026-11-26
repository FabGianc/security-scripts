#!/usr/bin/env python3
"""
Proxy HTTP con cache per la catena  client -> caching_proxy.py -> web_server.py

Differenze rispetto a ProxyServer.py:
- il server di destinazione (upstream) e' configurabile: --upstream-host e
  --upstream-port (default 127.0.0.1:12000, cioe' web_server.py);
- tutte le richieste vengono inoltrate a quell'upstream, qualunque sia
  l'host scritto dal client: il proxy non diventa un "open proxy";
- verso l'upstream la richiesta parte in absolute-form
  (GET http://host:porta/percorso), come fanno i proxy veri;
  con --origin-form parte invece come GET /percorso;
- aggiunge alla risposta l'intestazione  X-Cache: HIT | MISS
  per vedere a colpo d'occhio se la pagina arriva dalla cache;
- la cache usa come nome file l'hash SHA-256 dell'URL (niente path traversal)
  e salva solo le risposte 200 alle richieste GET;
- gestisce piu' client in parallelo.

Esempio (due terminali):
    python3 web_server.py --port 12000 --root ./www
    python3 caching_proxy.py --listen-port 8888 --upstream-host 127.0.0.1 --upstream-port 12000
    curl -i http://127.0.0.1:8888/index.html      # X-Cache: MISS
    curl -i http://127.0.0.1:8888/index.html      # X-Cache: HIT
"""
import argparse
import hashlib
import os
import socket
import tempfile
import threading
from datetime import datetime
from urllib.parse import urlsplit

MAX_HEADER = 64 * 1024


def log(msg):
    print(f"[{datetime.now():%H:%M:%S}] [proxy] {msg}", flush=True)


def read_request_head(sock):
    data = b""
    while b"\r\n\r\n" not in data and len(data) < MAX_HEADER:
        chunk = sock.recv(4096)
        if not chunk:
            break
        data += chunk
    return data.split(b"\r\n\r\n", 1)[0].decode("iso-8859-1")


def recv_all(sock):
    chunks = []
    while True:
        chunk = sock.recv(65536)
        if not chunk:
            break
        chunks.append(chunk)
    return b"".join(chunks)


def add_header(response, name, value):
    """Inserisce un'intestazione subito dopo la status line."""
    status, sep, rest = response.partition(b"\r\n")
    return status + sep + f"{name}: {value}\r\n".encode() + rest


class Cache:
    def __init__(self, directory, enabled=True):
        self.enabled = enabled
        self.dir = os.path.realpath(directory)
        if enabled:
            os.makedirs(self.dir, exist_ok=True)

    def _path(self, key):
        return os.path.join(self.dir, hashlib.sha256(key.encode()).hexdigest())

    def get(self, key):
        if not self.enabled:
            return None
        try:
            with open(self._path(key), "rb") as f:
                return f.read()
        except FileNotFoundError:
            return None

    def put(self, key, response):
        if not self.enabled:
            return
        # scrittura atomica: file temporaneo + rename, sicura con piu' thread
        fd, tmp = tempfile.mkstemp(dir=self.dir)
        with os.fdopen(fd, "wb") as f:
            f.write(response)
        os.replace(tmp, self._path(key))


def handle(conn, addr, args, cache):
    with conn:
        conn.settimeout(10)
        try:
            head = read_request_head(conn)
            parts = head.split("\r\n", 1)[0].split()
            if len(parts) != 3:
                conn.sendall(b"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                return
            method, target, _ = parts
            if method not in ("GET", "HEAD"):
                conn.sendall(b"HTTP/1.1 405 Method Not Allowed\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                log(f"{addr[0]} {method} {target} -> 405")
                return

            # Dal client accettiamo sia /percorso sia http://qualsiasi-host/percorso:
            # in entrambi i casi teniamo solo percorso e query.
            u = urlsplit(target)
            path = (u.path or "/") + (f"?{u.query}" if u.query else "")
            upstream = f"{args.upstream_host}:{args.upstream_port}"
            url = f"http://{upstream}{path}"

            if method == "GET":
                cached = cache.get(url)
                if cached is not None:
                    conn.sendall(add_header(cached, "X-Cache", "HIT"))
                    log(f"{addr[0]} GET {path} -> HIT")
                    return

            request_target = path if args.origin_form else url
            request = (f"{method} {request_target} HTTP/1.1\r\n"
                       f"Host: {upstream}\r\n"
                       f"Via: 1.1 security-scripts-proxy\r\n"
                       "Connection: close\r\n\r\n")
            try:
                with socket.create_connection((args.upstream_host, args.upstream_port), timeout=10) as up:
                    up.sendall(request.encode())
                    response = recv_all(up)
            except OSError as e:
                conn.sendall(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                log(f"{addr[0]} {method} {path} -> 502 (upstream {upstream} non raggiungibile: {e})")
                return

            status_line = response.split(b"\r\n", 1)[0].decode("iso-8859-1")
            if method == "GET" and status_line.split(" ")[1:2] == ["200"]:
                cache.put(url, response)
            conn.sendall(add_header(response, "X-Cache", "MISS"))
            log(f"{addr[0]} {method} {path} -> MISS, upstream: {status_line}")
        except (socket.timeout, ConnectionError) as e:
            log(f"{addr[0]} connessione interrotta: {e}")


def main():
    ap = argparse.ArgumentParser(description="Proxy HTTP con cache verso un upstream configurabile")
    ap.add_argument("--listen-host", default="127.0.0.1", help="indirizzo di ascolto (default 127.0.0.1)")
    ap.add_argument("--listen-port", type=int, default=8888, help="porta di ascolto (default 8888)")
    ap.add_argument("--upstream-host", default="127.0.0.1", help="host del server di destinazione (default 127.0.0.1)")
    ap.add_argument("--upstream-port", type=int, default=12000, help="porta del server di destinazione (default 12000)")
    ap.add_argument("--cache-dir", default="cache", help="cartella della cache (default ./cache)")
    ap.add_argument("--no-cache", action="store_true", help="disattiva la cache")
    ap.add_argument("--origin-form", action="store_true",
                    help="inoltra GET /percorso invece di GET http://host:porta/percorso")
    args = ap.parse_args()

    cache = Cache(args.cache_dir, enabled=not args.no_cache)
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((args.listen_host, args.listen_port))
    srv.listen(16)
    log(f"in ascolto su {args.listen_host}:{args.listen_port} -> upstream "
        f"{args.upstream_host}:{args.upstream_port}, cache "
        f"{cache.dir if cache.enabled else 'disattivata'}")
    try:
        while True:
            conn, addr = srv.accept()
            threading.Thread(target=handle, args=(conn, addr, args, cache), daemon=True).start()
    except KeyboardInterrupt:
        log("arrestato")
    finally:
        srv.close()


if __name__ == "__main__":
    main()
