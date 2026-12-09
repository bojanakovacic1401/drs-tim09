# Platforma za razmenu planinarskih staza i uspona

DRS 2026/2027 — etapa 1/10. Ovaj paket sadrži početnu infrastrukturu, bez registracije, korisničkih modela, JWT-a ili poslovne logike. Socket.IO je konfigurisan, ali nema aplikacionih događaja.

## Pokretanje (Windows PowerShell, Docker Desktop)

U direktorijumu projekta:

```powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose ps
docker compose logs engine --tail 50
Invoke-RestMethod http://localhost:5000/api/health
```

Otvori http://localhost:5173. Engine treba da vrati HTTP 200 i `status: ok` ako su baza i Redis dostupni. HTTP 503 znači da je najmanje jedna zavisnost nedostupna. UI je dijagnostički ekran, ne finalna početna stranica.

Provera pada Redis-a (samo razvojno):

```powershell
docker compose stop redis
# osveži status na UI-ju: Redis treba da bude nedostupan
docker compose start redis
# kada Redis ponovo postane dostupan, osveži status
```

Zaustavljanje: `docker compose down` (bez `-v`, da se sačuvaju podaci).

## Alternativno: lokalni Engine sa venv i lokalni Client

Pokreni samo bazu i Redis u Docker-u: `docker compose up -d database redis`.
U `engine` direktorijumu:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

U drugom terminalu, u `client` direktorijumu:

```powershell
npm.cmd install
npm.cmd run dev
```

Koristi `.env` iz korena projekta. Engine lokalno pristupa bazi na portu 5433, Redis-u na 6380. Docker Engine koristi imena servisa i interne portove 5432/6379. Ne pokretati lokalni Engine/Client istovremeno sa njihovim kontejnerima na istim portovima.

## Struktura

- `engine/app/__init__.py`: Flask application factory i registracija Blueprint-a.
- `engine/app/config.py`: konfiguracija iz okruženja.
- `engine/app/extensions.py`: SQLAlchemy, migracije, Redis i Socket.IO.
- `engine/app/blueprints/health/routes.py`: REST provera dostupnosti.
- `engine/app/models`, `repositories`, `services`, `workers`: pripremljeni paketi za naredne etape.
- `client/src/services/healthService.js`: HTTP zahtev klijenta ka Engine-u.
- `client/vite.config.js`: proxy za REST i Socket.IO. Klijent nikada ne poziva bazu ili Redis direktno.
- `compose.yaml`: četiri kontejnera i dva trajna volumena.

Za test preko drugog računara koristi IP hosta na portu 5173 i dozvoli ga u firewall-u. Za budući Socket.IO dodaj stvarni origin klijenta u CLIENT_ORIGINS. Ovaj razvojni režim nije produkcijski. Lozinka u .env.example je samo lokalni primer; promeni je pre deljenja ili deployment-a. Portovi baze i Redis-a su vezani za localhost.

## Sledeća etapa

User model, migracija baze, registracija, hešovanje lozinki, JWT, tri neuspešne prijave u Redis-u i odjava sa blacklistom. Nema tabela korisnika u ovoj etapi.
