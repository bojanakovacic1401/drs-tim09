# Platforma za razmenu planinarskih staza i uspona
DRS 2026/2027 — etapa 6/10 (60%). Kompletna kumulativna verzija od 10% do 60%.

## Brzo pokretanje (Windows PowerShell + Docker Desktop)

Ako već imaš prethodnu verziju, kopiraj sadržaj ovog direktorijuma preko nje,
uz zamenu fajlova. Zadrži svoj `.git` i postojeći `.env`. Nemoj koristiti
`docker compose down -v` — to briše trajne podatke.

Ako pokrećeš od nule:

```powershell
Copy-Item .env.example .env
```

U .env podesi sopstvenu nasumičnu JWT_SECRET_KEY umesto primer vrednosti.
Ako prelaziš sa prethodne verzije, zadrži postojeće vrednosti. Ako Compose prijavi da JWT_SECRET_KEY nedostaje, u PowerShell-u dopiši novu tajnu samo ako je nema:

```powershell
$secret = -join (1..4 | ForEach-Object { [guid]::NewGuid().ToString("N") })
Add-Content .env "`nJWT_SECRET_KEY=$secret"
```

Nova SMTP polja nisu obavezna:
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

Nove tabele `trails`, `trail_images`, `trail_ratings`, `trail_favorites`,
`trail_comments` i `comment_images` se kreiraju automatski kroz postojeću
inicijalizaciju `db.create_all()`. Sve tabele iz prethodnih etapa ostaju.
Tabela `users` ostaje ista; nema brisanja ili migracije postojećih podataka.
Ako prelaziš direktno sa 20%, prijavi se ponovo zbog provere promene lozinke uvedene u 30%.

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

## Etape 4 i 5 (50%) — staze i interakcije

Napravi verifikovanog autora tako što planinar pošalje zahtev kroz UI, a
administrator ga odobri. U prozoru planinara klikni **Osveži status** u
delu profila. Autor sada ima dugme **Nova staza**.

### Primer podataka za stazu

- Naziv: Stara planina – uspon na Midžor
- Masiv: Stara planina
- Tip: Uspon na vrh
- Dužina: 16.5 km; uspon: 750 m; najviša tačka: 2169 m
- Koordinate: 43.394, 22.679 (primer za testiranje; autor unosi proverene GPS podatke)
- Sezona: leto/jesen; doba polaska: 07:00
- Trajanje: 360 minuta; težina: srednja; grupa: 4
- Oprema: voda, planinarske cipele, zaštita od sunca
- Deonice (svaka u posebnom redu): polazak, uspon, povratak
- Oznake: markirana, izvor vode, dom, pogodna za decu, ljubimci (checkbox)
- Slika: izaberi svoju JPEG/PNG/WebP sliku do 5 MB.

Primer je zamišljen kao testni unos, ne proverena planinarska preporuka.

### Demonstracija novih funkcionalnosti

1. Autor kreira stazu sa slikom, zatim menja dužinu ili sliku.
2. Drugi nalog vidi stazu u listi i detaljima, pretražuje po nazivu/masivu,
   filtrira težinu i ne može menjati ili brisati tuđu stazu.
3. Planinar ocenjuje stazu 1–5. Ponovni unos menja prethodnu ocenu, ne pravi
   duplikat; može ukloniti ocenu. Autor ne može oceniti sopstvenu stazu.
4. Planinar dodaje stazu u omiljene, otvara karticu Omiljene, zatim uklanja.
5. Planinar ili autor objavljuje komentar sa naslovom, tekstom i opcionalnom
   slikom. Može izmeniti ili obrisati sopstveni komentar. Mejl autoru staze
   stiže u lokalni Mailpit; postojeći email worker ga šalje iz SQL outbox-a.
6. Najpopularnije staze se rangiraju po prosečnoj oceni, zatim broju omiljenih
   i broju ocena. Prvi REST poziv kešira rezultat, naredni čita Redis.
7. Brisanje staze uklanja povezane slike, ocene, omiljene i komentare kroz
   PostgreSQL foreign keys ON DELETE CASCADE. Brisanje autora kroz admin panel
   uklanja i njegove staze. Mejlovi koji su već u outbox-u ostaju istorija slanja.

### Novi REST endpointovi

Svi zahtevaju važeći JWT. Za POST/PUT staze šalju se multipart podaci:
polje `data` je JSON, `image` je fajl (obavezan kod kreiranja, opcion kod
izmene). PUT sa JSON-om bez slike koristi postojeću sliku. Isto važi za
komentare, osim što slika nije obavezna ni kod kreiranja.

| Metod | Putanja | Funkcija |
|---|---|---|
| GET | /api/trails | Lista sa q, difficulty, scope, offset i limit |
| GET | /api/trails/popular | Najpopularnijih 10, Redis keš |
| POST | /api/trails | Nova staza (AUTHOR) |
| GET | /api/trails/{id} | Detalji, autor, prosek, sopstvena ocena i omiljeno |
| PUT | /api/trails/{id} | Izmena staze (vlasnik) |
| DELETE | /api/trails/{id} | Brisanje staze (vlasnik) |
| GET | /api/trails/{id}/image | Slika staze |
| PUT/DELETE | /api/trails/{id}/rating | Unos/izmena ili brisanje sopstvene ocene |
| PUT/DELETE | /api/trails/{id}/favorite | Dodavanje ili uklanjanje omiljene staze |
| GET/POST | /api/trails/{id}/comments | Lista ili novi komentar |
| PUT/DELETE | /api/trails/{id}/comments/{comment_id} | Izmena ili brisanje sopstvenog komentara |
| GET | /api/trails/{id}/comments/{comment_id}/image | Slika komentara |

JSON polja staze: name, mountain_range, trail_type, length_km,
elevation_gain_m, highest_point_m, latitude, longitude, season, departure_time,
duration_minutes, difficulty (EASY/MEDIUM/HARD), group_size, equipment,
route_steps (niz stringova), marked, water_source, mountain_hut,
child_friendly, pets_allowed (boolean). Polje author_id se nikada ne uzima
iz korisničkog zahteva. Komentar: title, text, opciono remove_image (boolean).
Ocena: {"score": 1} do {"score": 5}. Liste su paginirane; scope može biti
all, mine ili favorites.

### Redis strategija

- `cache:popular-trails:generation`: brojač verzije keša.
- `cache:popular-trails:<generation>`: JSON lista globalnih podataka,
  bez privatnih korisničkih oznaka, TTL 600 sekundi.
- GET /api/trails/popular vraća `cached: true` kada je pogodio keš.
- Nakon uspešne SQL transakcije kreiranja, izmene ili brisanja staze, ocene,
  omiljene, komentara, izmene profila ili brisanja korisnika, broj generacije
  raste. Stari ključevi ističu sami. Ako invalidacija ne uspe, prethodni
  zapis svakako ističe po TTL-u. Pristup Redis-u u autentifikaciji i dalje je
  obavezan, a sam keš može koristiti SQL fallback.
- Top autori su dodati u etapi 60%. Prognoza i circuit breaker dolaze kasnije.

Slike se validiraju i konvertuju u JPEG do 1600 px, čuvaju u bazi i dohvataju
uz JWT. Korisničke profilne slike ostaju do 512 px. Maksimalan ulazni fajl je 5 MB.

### Testovi

Dodati su testovi staza, privilegija, validacije, interakcija, brisanja
povezanih podataka i keširanja. Ukupno 16 automatizovanih testova.
Pokretati na razvojnoj bazi, uz zaustavljen email_worker (vidi komande iznad).
 
## Etapa 6 (60%) — dnevnik, praćenje i autori

- Planinar i autor mogu zabeležiti prelazak postojeće staze. Unose datum,
  trajanje u minutima, udaljenost, vremenske uslove i opcionu fotografiju.
  Sopstvene zapise mogu menjati i brisati iz dnevnika.
- Rekord je najkraće zabeleženo trajanje. Kod istog trajanja prednost ima
  raniji datum, zatim manji ID. Rekord se računa ponovo posle izmene ili brisanja.
- Praćenje staze je nezavisno od omiljenih. Novi prelazak šalje obaveštenje
  pratiocima, osim korisniku koji ga je upravo uneo. Izmene i brisanja
  postojećeg prelaska ne stvaraju nova obaveštenja.
- Obaveštenja se čuvaju u PostgreSQL-u. Socket.IO šalje samo signal za
  osvežavanje privatne liste. Redis pub/sub prenosi signale između Engine
  procesa. Po ponovnom povezivanju lista se ponovo učitava.
- Profil autora prikazuje ime, datum registracije, broj staza, prosek svih
  ocena njegovih staza i najvišu tačku među njegovim zabeleženim prelascima.
  Top 5 autora se sortira po proseku, broju ocena i ID-u. Keš u Redis-u ima
  TTL 600 s i invalidira se posle relevantnih izmena. Privatni podaci nisu
  deo javnog profila.

### Novi API endpointovi

Svi zahtevaju JWT. Za unos i izmenu prelaska šalji JSON ili multipart sa
poljem `data` (JSON) i opcionim poljem `image`. Za uklanjanje slike pri
izmeni pošalji `remove_image: true`.

| Metod | Putanja | Funkcija |
|---|---|---|
| GET/POST | /api/trails/{id}/completions | Prelasci / novi prelazak |
| GET | /api/trails/{id}/record | Najbrži prelazak ili null |
| GET | /api/users/me/completions | Moj dnevnik |
| PUT/DELETE | /api/completions/{id} | Izmena / brisanje svog zapisa |
| GET | /api/completions/{id}/image | Fotografija prelaska |
| GET | /api/trails/{id}/following | Status praćenja |
| PUT/DELETE | /api/trails/{id}/follow | Prati / prestani da pratiš |
| GET | /api/notifications | Moja obaveštenja i broj nepročitanih |
| PATCH | /api/notifications/{id}/read | Označi kao pročitano |
| POST | /api/notifications/read-all | Označi sva kao pročitana |
| GET | /api/authors/top | Top 5 autora, Redis keš |
| GET | /api/authors/{id} | Profil i staze autora |
| GET | /api/authors/{id}/image | Profilna slika autora |

Primer podataka prelaska:

```json
{"completed_on":"2026-01-10","duration_minutes":180,"distance_km":12.5,"weather":"SUNNY"}
```

Vreme može biti SUNNY, CLOUDY, RAIN, SNOW ili FOG. Liste podržavaju `limit`
(1–50) i `offset`. Slike se validiraju kao u prethodnoj etapi.

### Demonstracija odbrane

1. Prijavi dva različita planinara u odvojenim prozorima pregledača.
2. Prvi otvara postojeću stazu i bira „Prati stazu“.
3. Drugi na istoj stazi bira „Zabeleži prelazak“ i sačuva podatke.
4. Prvom se pojavljuje novo obaveštenje. Otvori ga i označi kao pročitano.
5. Drugi otvara „Moj dnevnik“, menja trajanje i proverava rekord na stazi.
6. Otvori profil autora staze i „Top autori“ radi prikaza statistike.

Nove tabele nastaju pri pokretanju Engine-a kroz `db.create_all()`. Postojeći
podaci iz 50% ostaju. Pre pokretanja sačuvaj svoj `.env` i koristi
`docker compose up --build -d`. Ako si raspakovao ZIP preko projekta, pokreni
komandu iz direktorijuma sa `compose.yaml`.

### Provere

Automatizovani testovi pokrivaju prethodne etape i nove aktivnosti, prava
pristupa, rekord, praćenje, izolaciju Socket.IO obaveštenja, keš i kaskadno
brisanje. Na razvojnoj bazi pokreni testove prema uputstvu iznad.

## Sledeće (70% i dalje)

Prognoza, circuit breaker, upozorenja o nevremenu i PDF izveštaji ostaju za
sledeće etape. Procenat predstavlja etapu razvoja, uz proveru kriterijuma
predmeta na odbrani.
