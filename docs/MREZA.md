# Rad na više računara

Primeri koriste računar A sa adresom 192.168.1.10 i računar B sa adresom
192.168.1.11. Zameni ih stvarnim IPv4 adresama koje vidiš kroz `ipconfig`.
Računari treba da imaju međusobnu mrežnu vezu. Komande se izvršavaju iz
projektnog direktorijuma u PowerShell-u.

## Jedan server, više pregledača

Na računaru A pokreni ceo projekat. Dodaj tačnu adresu klijenta u dozvoljene
origine, uz postojeće lokalne adrese.

```powershell
$env:CLIENT_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173,http://192.168.1.10:5173"
docker compose up --build -d
```

Na računaru B otvori http://192.168.1.10:5173 u pregledaču. Nginx na računaru
A prosleđuje API i WebSocket zahteve Engine-u. Direktno izlaganje Engine porta
nije potrebno u ovom rasporedu.

Ako Windows Firewall blokira pristup klijentu, iz administratorskog PowerShell-a
na računaru A dozvoli port samo na privatnoj mreži.

```powershell
New-NetFirewallRule -DisplayName "DRS Client 5173" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 5173 -Profile Private
```

## Client i Engine na različitim računarima

Ovaj raspored stvarno raspoređuje komponente na dve mašine. Računar A izvršava
Engine, njegove workere, PostgreSQL, Redis i Mailpit. Računar B izvršava Client
u posebnom Docker kontejneru.

Na računaru A izvrši sledeće. Promene u promenljivama važe za trenutni
PowerShell prozor. Iste vrednosti možeš trajno upisati u njegov .env.

```powershell
$env:ENGINE_BIND_ADDRESS = "0.0.0.0"
$env:CLIENT_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173,http://192.168.1.10:5173,http://192.168.1.11:5173"
docker compose up --build -d database redis mailpit engine email_worker weather_worker report_worker
```

Ako je potrebno, na privatnoj mreži dozvoli Engine port računaru B.

```powershell
New-NetFirewallRule -DisplayName "DRS Engine from Client" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 5000 -RemoteAddress 192.168.1.11 -Profile Private
```

Na računaru B kopiraj projekat i koristi izdvojeni Compose fajl. Za ovaj
raspored klijentu nisu potrebni SQL kredencijali ili JWT tajna.

```powershell
$env:ENGINE_UPSTREAM = "192.168.1.10:5000"
docker compose -f compose.client.yaml up --build -d
```

Zatim na računaru B otvori http://localhost:5173 ili http://192.168.1.11:5173 .
Browser šalje zahteve Nginx-u na računaru B, koji ih prosleđuje Engine-u na A.
Origin klijenta ostaje prosleđen i Engine ga proverava prema CLIENT_ORIGINS.
PostgreSQL i Redis ostaju u internoj Docker mreži, uz lokalne host portove.

## Provera pre odbrane

1. Na A proveri `docker compose ps` i http://localhost:5000/api/health .
2. Na B proveri `Test-NetConnection 192.168.1.10 -Port 5000` za raspored sa
   odvojenim Client-om, odnosno port 5173 za raspored sa jednim serverom.
3. Otvori klijent na oba računara i prijavi dva različita korisnika.
4. Prvi korisnik prati stazu i otvara obaveštenja. Proveri poruku da je WebSocket povezan.
5. Drugi korisnik beleži novi prelazak. Prvi treba da dobije novo obaveštenje bez refresh-a.
6. Proveri PDF preuzimanje i sliku staze kroz proxy na B.

Ako se stranica otvara, ali WebSocket ne radi, proveri tačan origin, protokol
http/https, adresu i port u CLIENT_ORIGINS. Nemoj menjati tajnu između Engine-a
i njegovih workera. Za ovu školsku LAN konfiguraciju primeri koriste HTTP.
Za javno objavljivanje dodaju se domen i TLS na ulazu.
