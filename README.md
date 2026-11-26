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
| `WebServer.py` | HTTP | Web server minimale che serve i file della cartella corrente (porta 12000) | — |
| `ProxyServer.py` | HTTP | Proxy HTTP con cache su disco (porta 8888) | — |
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
python3 ProxyServer.py <ip_del_proxy>
```

**SMTP.py**: prima di lanciarlo inserisci nel file il mittente, il
destinatario e le credenziali codificate in Base64. Con Gmail serve una
[password per le app](https://support.google.com/accounts/answer/185833), non
la password dell'account. **Non fare commit del file con le credenziali
dentro.**

## Limiti noti

- `WebServer.py` apre il percorso richiesto senza validarlo: chi lo raggiunge
  può leggere file al di fuori della cartella (path traversal). È un buon
  esempio di vulnerabilità da studiare, ma è un motivo in più per tenerlo solo
  su `localhost`.
- `ProxyServer.py` deriva da uno scheletro scritto per Python 2: alcune
  chiamate (`send` con stringhe, `makefile`) vanno adattate per funzionare con
  Python 3.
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
