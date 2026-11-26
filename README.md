# security-scripts

Script Python didattici di networking e sicurezza, scritti come esercizi di
socket programming per capire come funzionano i protocolli "dal basso":
ICMP, UDP, HTTP e SMTP implementati direttamente sui socket, senza librerie
di alto livello.

> ⚠️ **Uso esclusivamente didattico e in laboratorio autorizzato.**
> Gli script sono pensati per una rete di test o per host di cui si ha il
> controllo. Non usarli contro sistemi o reti di terzi senza autorizzazione
> scritta. Il codice è volutamente semplice e **non è adatto alla produzione**:
> i server non vanno esposti su Internet.

## Contenuto

| Script | Protocollo | Cosa fa | Privilegi |
|---|---|---|---|
| `ICMP_Ping.py` | ICMP | Ping implementato con raw socket: costruisce il pacchetto Echo Request, calcola il checksum e misura l'RTT | root / amministratore |
| `Traceroute.py` | ICMP | Traceroute con raw socket: invia pacchetti con TTL crescente e legge i Time Exceeded dei router | root / amministratore |
| `trace_scapy.py` | ICMP/TCP | Traceroute con [Scapy](https://scapy.net/) e grafico del percorso | root / amministratore |
| `UDPPinger.py` | UDP | Server UDP che risponde in maiuscolo, simulando una perdita del 40% dei pacchetti | — |
| `WebServer.py` | HTTP | Web server minimale che serve i file della cartella corrente (porta 12000), con blocco del path traversal | — |
| `ProxyServer.py` | HTTP | Proxy HTTP con cache su disco (porta 8888) verso siti HTTP sulla porta 80 | — |
| `proxy-chain/` | HTTP | Proxy con cache e web server configurabili, pensati per lavorare in coppia (vedi sotto) | — |
| `SMTP.py` | SMTP | Client SMTP che dialoga col server comando per comando (EHLO, STARTTLS, AUTH LOGIN, MAIL FROM, RCPT TO, DATA) | — |

Gli esercizi seguono lo schema dei laboratori di socket programming del testo
*Computer Networking: A Top-Down Approach* (Kurose & Ross).

## Requisiti

- Python 3.8 o superiore
- Solo per `trace_scapy.py`: `pip install -r requirements.txt` (Scapy; per il
  grafico servono anche Graphviz e ImageMagick)

## Uso

```bash
# ping e traceroute: chiedono l'host in input
sudo python3 ICMP_Ping.py
sudo python3 Traceroute.py
sudo python3 trace_scapy.py

# server UDP sulla porta 12000
python3 UDPPinger.py

# web server sulla porta 12000: aprire http://localhost:12000/<file>
python3 WebServer.py

# proxy sulla porta 8888: aprire http://localhost:8888/www.example.com
# (solo siti in HTTP; si puo' indicare la porta: /host:8080/pagina)
python3 ProxyServer.py <ip_del_proxy>
```

## proxy-chain: proxy e web server in coppia

`WebServer.py` e `ProxyServer.py` sono due esercizi indipendenti. La cartella
`proxy-chain/` contiene una versione dei due pensata per lavorare insieme:

```
client (browser, curl)  ->  caching_proxy.py :8888  ->  web_server.py :12000
```

```bash
cd proxy-chain
python3 web_server.py --port 12000 --root ./www                       # terminale 1
python3 caching_proxy.py --listen-port 8888 \
        --upstream-host 127.0.0.1 --upstream-port 12000              # terminale 2

curl -i http://127.0.0.1:8888/index.html    # X-Cache: MISS (scaricata dal web server)
curl -i http://127.0.0.1:8888/index.html    # X-Cache: HIT  (servita dalla cache)
```

**web_server.py**
- `--host`, `--port`, `--root`: indirizzo, porta e cartella da servire
- accetta la richiesta sia in *origin-form* (`GET /index.html`) sia in
  *absolute-form* (`GET http://host:12000/index.html`), la forma usata dai proxy
- GET e HEAD, una connessione per thread, `Content-Type` ricavato dall'estensione
- path traversal bloccato (anche con `%2e%2e` e `%2f`): risposta 403

**caching_proxy.py**
- `--listen-host`, `--listen-port`: dove ascolta il proxy
- `--upstream-host`, `--upstream-port`: il server di destinazione
- `--cache-dir`, `--no-cache`: cartella della cache o cache disattivata
- `--origin-form`: inoltra `GET /percorso` invece dell'URL completo
- inoltra **sempre** all'upstream configurato, anche se il client indica un
  altro host: non è un open proxy
- intestazione `X-Cache: HIT|MISS`; salva in cache solo le risposte 200 alle GET,
  con nome file = SHA-256 dell'URL

Funziona anche configurando il proxy nel client: `curl -x http://127.0.0.1:8888 http://qualsiasi/index.html`.

**SMTP.py**: prima di lanciarlo inserisci nel file il mittente, il
destinatario e le credenziali codificate in Base64. Con Gmail serve una
[password per le app](https://support.google.com/accounts/answer/185833), non
la password dell'account. **Non fare commit del file con le credenziali
dentro.**

## Note di sicurezza e limiti noti

- Nella prima versione `WebServer.py` apriva il percorso richiesto senza
  validarlo, e chi lo raggiungeva poteva leggere qualsiasi file fuori dalla
  cartella (`GET /../file`): un path traversal da manuale. Ora il percorso
  viene decodificato, normalizzato e confrontato con la cartella radice, e le
  richieste che ne escono ricevono 403. Lo stesso problema c'era nella cache
  di `ProxyServer.py`, dove il nome del file era scelto dal client: ora è
  l'hash dell'URL.
- I proxy non gestiscono HTTPS (metodo `CONNECT`) né le connessioni
  persistenti: ogni richiesta usa una connessione nuova.
- La cache non tiene conto di `Cache-Control` o `Expires`: una pagina resta in
  cache finché non svuoti la cartella.
- `UDPPinger.py` contiene solo il lato server: il client va scritto come
  esercizio, oppure si può usare `nc -u localhost 12000`.

## Risorse correlate

Script di terze parti che ho usato nei miei laboratori, disponibili presso i
rispettivi autori:

- Scanner di rete multithread e web crawler ricorsivo: serie
  *Python for Hackers* su [hacklido.com](https://hacklido.com/) e
  [calc1f4r/Recusive-web-crawler](https://github.com/calc1f4r/Recusive-web-crawler)
- Scansione della LAN con python-nmap: gist di [omiq](https://gist.github.com/omiq)
- [nmap-vulners](https://github.com/vulnersCom/nmap-vulners)
- [linux-exploit-suggester](https://github.com/mzet-/linux-exploit-suggester)
- [Windows-Exploit-Suggester](https://github.com/AonCyberLabs/Windows-Exploit-Suggester)
- [LinEnum](https://github.com/rebootuser/LinEnum)

## Licenza

Distribuito con licenza [GNU General Public License v3.0](LICENSE).
Copyright (C) 2026 Pierfabrizio Giancola.
