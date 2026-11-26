#!/usr/bin/env python3
"""
Web server di origine per la catena  client -> caching_proxy.py -> web_server.py

Differenze rispetto a WebServer.py:
- host, porta e cartella radice configurabili da riga di comando;
- accetta la richiesta sia in origin-form   (GET /index.html HTTP/1.1)
  sia in absolute-form                      (GET http://host:12000/index.html HTTP/1.1),
  che e' la forma usata dai proxy (RFC 9112, par. 3.2);
- gestisce piu' connessioni in parallelo (un thread per client);
- supporta GET e HEAD;
- blocca il path traversal: nessun file fuori dalla cartella radice.

Esempio:
    python3 web_server.py --host 127.0.0.1 --port 12000 --root ./www
"""
import argparse
import mimetypes
import os
import socket
import threading
from datetime import datetime
from urllib.parse import unquote, urlsplit

MAX_HEADER = 64 * 1024


def log(msg):
    print(f"[{datetime.now():%H:%M:%S}] [web] {msg}", flush=True)


def read_request_head(sock):
    """Legge la richiesta fino alla riga vuota che chiude le intestazioni."""
    data = b""
    while b"\r\n\r\n" not in data and len(data) < MAX_HEADER:
        chunk = sock.recv(4096)
        if not chunk:
            break
        data += chunk
    return data.split(b"\r\n\r\n", 1)[0].decode("iso-8859-1")


def target_to_path(target):
    """Estrae il percorso da una request-target in origin-form o absolute-form."""
    if target.startswith("/"):
        return urlsplit(target).path                  # origin-form
    parts = urlsplit(target)
    if parts.scheme in ("http", "https") and parts.netloc:
        return parts.path or "/"                      # absolute-form
    return None


def resolve(root, url_path):
    """Percorso sul disco del file richiesto, oppure None se esce da root."""
    path = unquote(url_path)
    if "\x00" in path:
        return None
    candidate = os.path.realpath(os.path.join(root, path.lstrip("/")))
    if os.path.commonpath([root, candidate]) != root:
        return None
    if os.path.isdir(candidate):
        candidate = os.path.join(candidate, "index.html")
    return candidate


def send(sock, status, body=b"", ctype="text/html; charset=utf-8", head_only=False):
    header = (f"HTTP/1.1 {status}\r\n"
              f"Content-Type: {ctype}\r\n"
              f"Content-Length: {len(body)}\r\n"
              "Server: security-scripts-web\r\n"
              "Connection: close\r\n\r\n")
    sock.sendall(header.encode() + (b"" if head_only else body))


def page(code, text):
    return f"<html><body><h1>{code} {text}</h1></body></html>\n".encode()


def handle(conn, addr, root):
    with conn:
        conn.settimeout(10)
        try:
            head = read_request_head(conn)
            request_line = head.split("\r\n", 1)[0]
            parts = request_line.split()
            if len(parts) != 3:
                send(conn, "400 Bad Request", page(400, "Bad Request"))
                log(f"{addr[0]} richiesta malformata")
                return
            method, target, _version = parts
            if method not in ("GET", "HEAD"):
                send(conn, "405 Method Not Allowed", page(405, "Method Not Allowed"))
                log(f"{addr[0]} {method} {target} -> 405")
                return
            head_only = method == "HEAD"

            url_path = target_to_path(target)
            if url_path is None:
                send(conn, "400 Bad Request", page(400, "Bad Request"), head_only=head_only)
                log(f"{addr[0]} {target} -> 400")
                return

            filepath = resolve(root, url_path)
            if filepath is None:
                send(conn, "403 Forbidden", page(403, "Forbidden"), head_only=head_only)
                log(f"{addr[0]} {target} -> 403 (path traversal bloccato)")
                return
            if not os.path.isfile(filepath):
                send(conn, "404 Not Found", page(404, "Not Found"), head_only=head_only)
                log(f"{addr[0]} {target} -> 404")
                return

            with open(filepath, "rb") as f:
                body = f.read()
            ctype = mimetypes.guess_type(filepath)[0] or "application/octet-stream"
            send(conn, "200 OK", body, ctype, head_only)
            form = "absolute-form" if not target.startswith("/") else "origin-form"
            log(f"{addr[0]} {method} {target} ({form}) -> 200, {len(body)} byte")
        except (socket.timeout, ConnectionError) as e:
            log(f"{addr[0]} connessione interrotta: {e}")
        except OSError as e:
            send(conn, "500 Internal Server Error", page(500, "Internal Server Error"))
            log(f"{addr[0]} errore: {e}")


def main():
    ap = argparse.ArgumentParser(description="Web server di origine (GET/HEAD, origin-form e absolute-form)")
    ap.add_argument("--host", default="127.0.0.1", help="indirizzo di ascolto (default 127.0.0.1)")
    ap.add_argument("--port", type=int, default=12000, help="porta di ascolto (default 12000)")
    ap.add_argument("--root", default=".", help="cartella dei file da servire (default: cartella corrente)")
    args = ap.parse_args()

    root = os.path.realpath(args.root)
    if not os.path.isdir(root):
        ap.error(f"la cartella {root} non esiste")

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((args.host, args.port))
    srv.listen(16)
    log(f"in ascolto su {args.host}:{args.port}, radice {root}")
    try:
        while True:
            conn, addr = srv.accept()
            threading.Thread(target=handle, args=(conn, addr, root), daemon=True).start()
    except KeyboardInterrupt:
        log("arrestato")
    finally:
        srv.close()


if __name__ == "__main__":
    main()
