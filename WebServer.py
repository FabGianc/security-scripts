"""
Web server minimale (esercizio di socket programming, Kurose & Ross).

Serve i file della cartella da cui viene lanciato, sulla porta 12000.
Uso:  python3 WebServer.py   ->   http://localhost:12000/<file>

Le richieste che cercano di uscire dalla cartella (es. /../file,
anche codificate come /%2e%2e/file) ricevono 403 Forbidden.
"""
from socket import *
import mimetypes
import os
import sys
from urllib.parse import unquote, urlsplit

serverPort = 12000
# Cartella radice: tutti i file serviti devono stare qui dentro
ROOT = os.path.realpath(os.getcwd())


def resolve_path(target):
    """Restituisce il percorso sul disco del file richiesto, oppure None
    se la richiesta punta fuori da ROOT (path traversal)."""
    path = unquote(urlsplit(target).path)       # toglie query string e %xx
    candidate = os.path.realpath(os.path.join(ROOT, path.lstrip("/")))
    if os.path.commonpath([ROOT, candidate]) != ROOT:
        return None
    return candidate


def send_response(sock, status, body, content_type="text/html; charset=utf-8"):
    header = (f"HTTP/1.1 {status}\r\n"
              f"Content-Type: {content_type}\r\n"
              f"Content-Length: {len(body)}\r\n"
              "Connection: close\r\n\r\n")
    sock.sendall(header.encode() + body)


def error_page(code, text):
    return f"<html><head></head><body><h1>{code} {text}</h1></body></html>\r\n".encode()


serverSocket = socket(AF_INET, SOCK_STREAM)
serverSocket.setsockopt(SOL_SOCKET, SO_REUSEADDR, 1)
# Prepare a server socket
serverSocket.bind(('', serverPort))
serverSocket.listen(1)
print('The server is ready to receive')

try:
    while True:
        # Establish the connection
        print('Ready to serve...')
        connectionSocket, addr = serverSocket.accept()

        try:
            message = connectionSocket.recv(1024).decode(errors="replace")
            parts = message.split()
            if len(parts) < 2:
                send_response(connectionSocket, "400 Bad Request", error_page(400, "Bad Request"))
                continue

            filepath = resolve_path(parts[1])
            if filepath is None:
                print('Path traversal bloccato:', parts[1])
                send_response(connectionSocket, "403 Forbidden", error_page(403, "Forbidden"))
                continue
            if not os.path.isfile(filepath):
                raise IOError(parts[1])

            # Lettura in binario: funziona anche con immagini e PDF
            with open(filepath, "rb") as f:
                outputdata = f.read()

            # Send the HTTP header and the content of the requested file to the client
            ctype = mimetypes.guess_type(filepath)[0] or "application/octet-stream"
            send_response(connectionSocket, "200 OK", outputdata, ctype)

        except (IOError, ValueError):
            # Send response message for file not found
            send_response(connectionSocket, "404 Not Found", error_page(404, "Not Found"))

        finally:
            # Close client socket
            connectionSocket.close()

except KeyboardInterrupt:
    print("\nServer arrestato.")

serverSocket.close()
sys.exit()
