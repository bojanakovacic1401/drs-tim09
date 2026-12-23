# Planinarske staze i usponi

DRS 2026/2027, etapa 95%. Kumulativna verzija sa svim funkcijama
prethodnih etapa. Procenat predstavlja plan razvoja, ne zvaničan broj poena.

## Pokretanje

Potreban je Docker Desktop sa uključenim Linux kontejnerima.
Kopiraj sadržaj novog projekta preko prethodne verzije i sačuvaj svoj `.git`
i postojeći `.env`. Ova verzija nadograđuje prethodnu etapu od 90%.

Ako pokrećeš prvi put, u PowerShell-u iz foldera projekta izvrši sledeće.

```powershell
Copy-Item .env.example .env
```

Za novu instalaciju zameni primer JWT tajne sopstvenom nasumičnom vrednošću.
Primer komande koja prikazuje nasumičnu vrednost nalazi se ispod. Upiši rezultat
kao JWT_SECRET_KEY u .env. Postojeću tajnu zadrži pri nadogradnji.

```powershell
-join (1..4 | ForEach-Object { [guid]::NewGuid().ToString("N") })
```

Zatim pokreni sve servise.

```powershell
docker compose up --build -d
docker compose ps
```

- Aplikacija je na http://localhost:5173 .
- Status je na http://localhost:5000/api/health .
- Lokalni inbox za testne mejlove je na http://localhost:8025 .
- PostgreSQL je lokalno na portu 5434, Redis na 6380.

Nove tabele se kreiraju pri pokretanju. Postojeći korisnici i podaci ostaju.
Nemoj koristiti `docker compose down -v` ako želiš da sačuvaš bazu.
Sve nove postavke imaju podrazumevane vrednosti i postojeći `.env` može ostati.

## Demonstracioni podaci

Opciono unesi demo podatke jednom komandom. Unos lozinke je skriven i traži
potvrdu. Ta lozinka važi za sve novokreirane demo naloge.

```powershell
docker compose exec engine flask --app run:app seed-demo
```

| Nalog | Uloga |
|---|---|
| admin@demo.planine.test | Administrator |
| ana@demo.planine.test | Autor |
| marko@demo.planine.test | Autor |
| jelena@demo.planine.test | Autor |
| luka@demo.planine.test | Autor |
| milica@demo.planine.test | Autor |
| iva@demo.planine.test | Planinar |
| nikola@demo.planine.test | Planinar |
| zahtev@demo.planine.test | Planinar sa zahtevom na čekanju |

Paket dodaje osam staza, 25 prelazaka, 24 ocene, komentare, omiljene i praćene
staze. Podaci, ilustracije, koordinate i opisi su primeri za proveru aplikacije.
Nisu provereni opisi za stvarno planinarenje. Demo ne šalje početne mejlove.

Ponovljena komanda čuva postojeće demo lozinke i izmene. Ako je neki ciljni
email već zauzet pre prvog unosa, komanda prekida unos i čuva postojeći nalog.
Obrisani ili naknadno izmenjeni demo podaci ne vraćaju se automatski.

Za sopstveni administratorski nalog koristi komandu ispod. Ona traži novu
lozinku i kreira nov nalog sa početnim profilnim podacima.

```powershell
docker compose exec engine flask --app run:app create-admin --email admin@planine.test
```

## Funkcije

- Registracija, JWT prijava, odjava i Redis blokada posle tri pogrešne prijave.
- Profil sa svim podacima i slikom, zahtev za autora i administratorska odluka.
- Kreiranje, izmena i brisanje staza uz proveru autorstva, pretragu i filtere.
- Ocene, omiljene staze, komentari sa slikama i mejl autoru o novom komentaru.
- Dnevnik prelazaka sa slikama, izmenom, brisanjem i rekordom staze.
- Praćenje staza i sačuvana obaveštenja preko privatnih Socket.IO soba.
- Profili autora, njihov najviši zabeleženi vrh i Top 5 autora.
- Uslovi na vrhu, trodnevna prognoza, rezervna kopija i circuit breaker.
- Periodična upozorenja o nevremenu, zaštita od duplikata i obaveštenja uživo.
- Administratorska statistika i PDF izveštaji u zasebnom worker procesu.

Glavna navigacija razdvaja staze, aktivnosti, profil i administraciju.
Veza za obaveštenja ostaje aktivna i dok korisnik pregleda druge odeljke.

## Arhitektura i konfiguracija

Postoje četiri logičke komponente, Client, Engine, PostgreSQL i Redis.
Client u Docker-u servira izgrađeni React preko Nginx-a. On prosleđuje
`/api/` i `/socket.io/` Engine-u. Engine koristi Gunicorn sa jednim procesom
i 20 niti, uz Flask-SocketIO u threading režimu. Zasebni Engine procesi su
`email_worker`, `weather_worker` i `report_worker`. Redis prenosi Socket.IO
signale između procesa. Mailpit služi kao lokalni razvojni SMTP inbox.

| Promenljiva | Podrazumevano | Namena |
|---|---|---|
| CLIENT_PORT | 5173 | Port aplikacije na hostu |
| CLIENT_BIND_ADDRESS | 0.0.0.0 | Adresa na kojoj je dostupan klijent |
| ENGINE_PORT | 5000 | Port Engine-a na hostu |
| ENGINE_BIND_ADDRESS | 127.0.0.1 | Bind Engine-a, za odvojen Client koristi 0.0.0.0 |
| CLIENT_ORIGINS | localhost i 127.0.0.1 na 5173 | Tačne dozvoljene adrese klijenta |
| POSTGRES_PORT | 5434 | Lokalni port PostgreSQL-a |
| REDIS_PORT | 6380 | Lokalni port Redis-a |
| MAILPIT_PORT | 8025 | Lokalni testni inbox |

Pri promeni portova klijenta uskladi CLIENT_ORIGINS. Za rad na dva računara
prati [uputstvo za mrežu](docs/MREZA.md).

Prognozu preuzima isključivo Engine sa Open-Meteo servisa. Potreban je
internet na računaru koji izvršava Engine i vremenski worker. API ključ
nije potreban za podrazumevani javni endpoint.

| Postavka prognoze | Podrazumevano |
|---|---|
| WEATHER_TIMEOUT_SECONDS | 6 s |
| WEATHER_CACHE_TTL | 1800 s |
| WEATHER_BACKUP_TTL | 21600 s |
| WEATHER_FAILURE_THRESHOLD | 5 grešaka |
| WEATHER_BREAK_SECONDS | 60 s |
| WEATHER_CHECK_INTERVAL_SECONDS | 1800 s |
| WEATHER_WIND_KMH | iznad 60 km/h, vetar ili udari |
| WEATHER_RAIN_HOURLY_MM | od 10 mm u satu |
| WEATHER_RAIN_24H_MM | od 30 mm u naredna 24 h |

Keš se deli prema koordinatama zaokruženim na dve decimale. Izmena koordinata
invalidira povezanu prognozu. Keš popularnih staza i autora traje 600 s, uz
invalidaciju posle izmena. Rezerva se prikazuje sa jasnom oznakom starosti.
Vremenski worker preskače rezervne podatke kada proverava nova upozorenja.
Breaker ima stanja CLOSED, OPEN i HALF_OPEN, zajednička svim procesima.

Za stvarno slanje mejlova podesi SMTP promenljive iz .env.example. Mailpit
prikazuje sadržaj lokalno i ne prosleđuje mejlove na stvarne adrese.

## Testovi

Backend ima 37 testova. Pokreći ih na lokalnoj razvojnoj bazi. Pre pokretanja
zaustavi worker procese da ne bi preuzeli testne PDF poslove ili mejlove.

```powershell
docker compose stop email_worker weather_worker report_worker
docker compose exec engine python -m unittest discover -s tests -v
docker compose start email_worker weather_worker report_worker
```

Ako su demo podaci već uneti, tri testa unosa demo podataka se preskaču i
čuvaju ih. Za punu proveru svih 37 testova koristi posebnu praznu razvojnu bazu.

Nginx kontejner sadrži već izgrađen klijent. Za njegovu ponovnu izgradnju
koristi `docker compose build client`. Lokalno se React i dalje razvija
komandama `npm.cmd ci` i `npm.cmd run dev` iz direktorijuma client.

## Dokumentacija i provera

- [Rad u mreži i na dva računara](docs/MREZA.md)
- [Rezultati izvršenih provera](VERIFICATION.md)

Za logove i stanje procesa koristi sledeće komande.

```powershell
docker compose ps
docker compose logs engine --tail 40
docker compose logs email_worker weather_worker report_worker --tail 40
```

Za lokalnu SQL rezervnu kopiju PowerShell-om napravi binarni dump u kontejneru,
pa ga kopiraj na host. Time se izbegava promena binarnih podataka kroz tekstualni
PowerShell izlaz.

```powershell
New-Item -ItemType Directory -Force backups
docker compose exec -T database sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f /tmp/drs-backup.dump'
docker compose cp database:/tmp/drs-backup.dump backups/drs-backup.dump
```

Ne commit-uj .env, lokalne lozinke ili rezervne kopije baze. Javno hostovanje
sa TLS-om ostaje opciona deployment aktivnost iz specifikacije.

## Naredne etape

100% dodaje završne API/browser scenarije, API dokumentaciju i scenario odbrane.
