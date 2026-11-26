"""
Proxy HTTP con cache (esercizio di socket programming, Kurose & Ross).

Uso:  python3 ProxyServer.py <server_ip>
      poi aprire  http://<server_ip>:8888/www.example.com/pagina.html

Il proxy scarica la pagina dal sito (porta 80, solo HTTP), la inoltra al
client e ne salva una copia nella cartella ./cache. Le richieste successive
per la stessa pagina vengono servite dalla cache.

I file di cache hanno come nome l'hash SHA-256 dell'URL: il client non
puo' scegliere dove scrivere sul disco (niente path traversal).
"""
from socket import *
import hashlib
import os
import sys

if len(sys.argv) <= 1:
    print('Usage: "python3 ProxyServer.py server_ip"\n[server_ip: It is the IP Address Of Proxy Server')
    sys.exit(2)

CACHE_DIR = os.path.join(os.getcwd(), "cache")
os.makedirs(CACHE_DIR, exist_ok=True)


def cache_path(url):
    """Percorso del file di cache: hash dell'URL, sempre dentro CACHE_DIR."""
    return os.path.join(CACHE_DIR, hashlib.sha256(url.encode()).hexdigest())


def recv_all(sock):
    """Legge dal socket finche' il server non chiude la connessione."""
    chunks = []
    while True:
        data = sock.recv(4096)
        if not data:
            break
        chunks.append(data)
    return b"".join(chunks)


# Create a server socket, bind it to a port and start listening
tcpSerSock = socket(AF_INET, SOCK_STREAM)
tcpSerSock.setsockopt(SOL_SOCKET, SO_REUSEADDR, 1)

# Fill in start.
# Define the port number to listen on
port = 8888  # You can change this port number as needed
tcpSerSock.bind((sys.argv[1], port))

# Start listening for incoming connections
tcpSerSock.listen(5)
# Fill in end.

try:
    while True:
        # Start receiving data from the client
        print('Ready to serve...')
        tcpCliSock, addr = tcpSerSock.accept()
        print('Received a connection from:', addr)

        try:
            message = tcpCliSock.recv(1024).decode(errors="replace")
            parts = message.split()
            if len(parts) < 2 or parts[0] != "GET":
                tcpCliSock.sendall(b"HTTP/1.0 400 Bad Request\r\n\r\n")
                continue

            # Extract the URL from the given message: /www.example.com/pagina.html
            url = parts[1].lstrip("/")
            if url.startswith("http://"):
                url = url[len("http://"):]
            hostn, _, path = url.partition("/")
            if not hostn or hostn == "favicon.ico":
                tcpCliSock.sendall(b"HTTP/1.0 404 Not Found\r\n\r\n")
                continue
            path = "/" + path
            print('Host:', hostn, 'Path:', path)

            cfile = cache_path(hostn + path)

            # Check whether the file exists in the cache
            if os.path.isfile(cfile):
                # Cache hit: il file contiene la risposta HTTP completa
                with open(cfile, "rb") as f:
                    outputdata = f.read()
                tcpCliSock.sendall(outputdata)
                print('Read from cache')
                continue

            # Cache miss: create a socket on the proxy server
            c = socket(AF_INET, SOCK_STREAM)
            c.settimeout(10)
            try:
                # Connect to the socket to port 80 (o alla porta indicata: host:porta)
                host, _, hport = hostn.partition(":")
                c.connect((host, int(hport) if hport else 80))

                # Ask port 80 for the file requested by the client
                request = (f"GET {path} HTTP/1.0\r\n"
                           f"Host: {hostn}\r\n"
                           "Connection: close\r\n\r\n")
                c.sendall(request.encode())

                # Read the response into a buffer
                response = recv_all(c)

                # Fill in start.
                # Send the response to the client and, if it is a 200 OK, store it in the cache
                tcpCliSock.sendall(response)
                if response.startswith((b"HTTP/1.0 200", b"HTTP/1.1 200")):
                    with open(cfile, "wb") as tmpFile:
                        tmpFile.write(response)
                # Fill in end.
            except Exception as e:
                print("Illegal request or unable to connect:", e)
                tcpCliSock.sendall(b"HTTP/1.0 502 Bad Gateway\r\n\r\n")
            finally:
                c.close()

        except Exception as e:
            print("Errore nella gestione della richiesta:", e)
        finally:
            # Close the client socket
            tcpCliSock.close()

except KeyboardInterrupt:
    print("\nProxy arrestato.")

tcpSerSock.close()
