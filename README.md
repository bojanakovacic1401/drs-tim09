# Platforma za razmenu planinarskih staza i uspona
DRS 2026/2027 — etapa 3/10 (30%). Nadogradnja prethodnih 10% i 20%.

## Brzo pokretanje (Windows PowerShell + Docker Desktop)

Ako već imaš prethodnu verziju, kopiraj sadržaj ovog direktorijuma preko nje,
uz zamenu fajlova. Zadrži svoj `.git` i postojeći `.env`. Nemoj koristiti
`docker compose down -v` — to briše trajne podatke.

Ako pokrećeš od nule:

```powershell
Copy-Item .env.example .env
```

U .env podesi sopstvenu nasumičnu JWT_SECRET_KEY umesto primer vrednosti.
Ako prelaziš sa 20%, zadrži postojeće vrednosti. Nova SMTP polja nisu obavezna:
Compose podrazumevano koristi lokalni Mailpit.

```powershell
docker compose up --build -d
docker compose ps
```

- Client: http://localhost:5173
- Engine health: http://localhost:5000/api/health
- PostgreSQL: 127.0.0.1:5434 (unutrašnji port ostaje 5432)
- Redis: 127.0.0.1:6380
- Mailpit: http://localhost:8025 (opciono promeni MAILPIT_PORT u .env ako je port zauzet)

Četiri glavne komponente ostaju iste (Client, Engine, PostgreSQL, Redis).
Engine sada ima dodatni nezavisni proces `email_worker`. Mailpit je lokalni
razvojni SMTP servis, samo za proveru sadržaja mejlova bez stvarnog slanja.

Nove tabele `profile_images`, `author_requests` i `email_notifications` se
kreiraju automatski kroz postojeću inicijalizaciju `db.create_all()`.
Tabela `users` ostaje ista; nema brisanja ili migracije postojećih podataka.
Prvi JWT tokeni iz etape 20% više nisu važeći zbog provere promene lozinke;
samo se prijavi ponovo.

## Kreiranje administratora

Registracija preko UI-ja uvek daje ulogu HIKER. Administrator se kreira
posebno, iz Engine kontejnera:

```powershell
docker compose exec engine flask --app run:app create-admin --email admin@planine.test
```

Unesi i potvrdi novu lozinku (minimum 8 znakova, unos je skriven).
Ne koristi email već postojećeg korisnika. Komanda kreira poseban admin nalog
sa početnim profilnim podacima koji mogu da se izmene. Ne promoviše
postojećeg korisnika i nema podrazumevanu administratorsku lozinku.

## Demonstracija na odbrani – korisnici i uloge

1. Otvori dve odvojene kartice (ili privatni prozor).
2. U jednoj se prijavi kao administrator, u drugoj registruj planinara i prijavi se.
3. Planinar menja profil ili postavlja sliku (PNG, JPEG, WebP, najviše 5 MB).
4. Planinar šalje zahtev za autora. Administrator dobija signal preko Socket.IO
   i njegova lista se osvežava bez ručnog refresh-a. Nije moguće imati dva aktivna zahteva.
5. Administrator bira Odobri ili Odbij (za odbijanje je razlog obavezan).
6. U prozoru planinara klikni Osveži status da vidiš odgovor i novu ulogu.
7. Otvori Mailpit na portu 8025; za nekoliko sekundi stiže mejl o odluci.
   Ovo je lokalni inbox, ne stvarno slanje na korisničku adresu.
8. Administrator može obrisati nalog planinara ili autora. Nalog administratora
   ne briše se preko panela. Brisanje automatski uklanja profilnu sliku,
   zahteve i sprečava dalje korišćenje postojećeg JWT-a.

Za stvarno slanje mejlova potrebno je podesiti SMTP_HOST, SMTP_PORT, SMTP_FROM,
SMTP_USERNAME, SMTP_PASSWORD i po potrebi SMTP_TLS=true ili SMTP_SSL=true u .env
i ponovo pokrenuti worker. U lokalnom razvoju ostavi Mailpit.
Nikada ne commit-uj .env niti prave lozinke.

## REST API

Svi /api/users i /api/admin endpointovi zahtevaju JWT u Authorization: Bearer TOKEN.
Admin ruta dodatno proverava aktuelnu ulogu u SQL bazi, ne samo u React-u.

| Metod | Putanja | Funkcija |
|---|---|---|
| GET | /api/health | Status PostgreSQL i Redis |
| POST | /api/auth/register | Registracija |
| POST | /api/auth/login | Prijava i JWT |
| GET | /api/auth/me | Podaci prijavljenog korisnika |
| POST | /api/auth/logout | Odjava i Redis blacklist |
| PUT | /api/users/me | Izmena svih profilnih polja; email/lozinka traže trenutnu lozinku |
| GET | /api/users/me/image | Preuzimanje profilne slike |
| POST | /api/users/me/image | Upload multipart/form-data polje image |
| DELETE | /api/users/me/image | Uklanjanje slike |
| GET | /api/users/me/author-requests | Sopstveni zahtevi |
| POST | /api/users/me/author-requests | Novi zahtev |
| GET | /api/admin/users | Lista korisnika |
| DELETE | /api/admin/users/{id} | Brisanje korisnika |
| GET | /api/admin/author-requests | Lista zahteva; opcioni ?status=PENDING |
| POST | /api/admin/author-requests/{id}/decision | JSON status APPROVED/REJECTED, reason |

## Organizacija

- `engine/app/models/`: SQLAlchemy modeli (User, ProfileImage, AuthorRequest, EmailNotification).
- `engine/app/repositories/`: pristup SQL bazi.
- `engine/app/services/`: validacija, autentifikacija, profili, zahtevi.
- `engine/app/blueprints/`: REST i Socket.IO.
- `engine/app/workers/email_worker.py`: proces redno obrađuje SQL outbox.
- `engine/app/commands.py`: Flask CLI za kreiranje administratora.
- `client/src/components/`: React komponente za prijavu, profil i administraciju.
- `client/src/services/`: HTTP komunikacija.
- `compose.yaml`: kontejneri, healthcheck, portovi i trajni volumeni.

Autor zahtev ima PENDING/APPROVED/REJECTED status. Zaključavanje reda korisnika
sprečava paralelne duplikate i dvostruko odlučivanje. Odluka i mejl za slanje
upisuju se u istoj SQL transakciji. Worker zaključava neobrađenu poruku,
poziva SMTP uz timeout i ponavlja slanje ako ne uspe. Isporuka je at-least-once:
pri prekidu procesa odmah nakon SMTP prihvatanja moguć je duplikat.
Slike su validirane, umanjene i čuvaju se u SQL bazi kao JPEG do 512x512.
Nema javnog upload direktorijuma. Socket.IO šalje samo signal za osvežavanje,
ne privatne podatke; REST administrativni pristup i dalje proverava JWT.

## Testiranje
```powershell
docker compose stop email_worker
docker compose exec engine python -m unittest discover -s tests -v
docker compose start email_worker
docker compose exec client npm run build
docker compose logs email_worker --tail 50
```

Integracioni testovi koriste privremene korisnike. Pokretati ih samo na lokalnoj
razvojnoj bazi i sa Mailpit konfiguracijom. Brišu privremene SQL naloge; testni
JWT blacklist ključevi ističu po TTL-u.

## Lokalni venv (alternativno)

Pokreni baze: `docker compose up -d database redis mailpit`. U engine:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app run:app init-db
.\.venv\Scripts\python.exe -m flask --app run:app create-admin --email admin@planine.test
.\.venv\Scripts\python.exe run.py
```

Za lokalni SMTP worker, Mailpit SMTP port mora biti dodatno objavljen (npr.
127.0.0.1:1025:1025), a SMTP_HOST mora biti 127.0.0.1. Najjednostavnije je
koristiti kompletan Docker Compose stack. U client direktorijumu `npm.cmd ci`
i `npm.cmd run dev`. Ne pokreći lokalni Engine/Client na istim portovima kao
njihove kontejnere. Za pristup sa drugog računara, dodati njegov tačan origin
(na primer http://IP_HOSTA:5173) u CLIENT_ORIGINS i podesiti firewall.

## Sledeće (40%)

Model i CRUD planinarskih staza, sa dozvolama autora i proverom vlasništva.
Staze, ocene, komentari, dnevnik, prognoza i PDF izveštaji još nisu deo ove etape.
Procenat predstavlja etapu razvoja, ne zvaničan broj poena.
