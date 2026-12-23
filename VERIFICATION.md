# Provere verzije od 95%

Ova etapa je izdvojena 22. decembra 2026. iz već pripremljene završne
verzije. Funkcionalni kod preuzet je iz verzija 80% i 100%.

## Ranije provere, 18. decembar 2026.

- U verziji od 80% prošla su 34 backend testa sa PostgreSQL-om i Redis-om.
  Provereni su Open-Meteo odgovor, vremenska upozorenja, PDF worker i PDF prikaz.
- U završnoj verziji prošlo je 37 backend testova, uključujući tri demo testa
  koja ova etapa već sadrži. Provereni su bezbedan ponovljen unos demo podataka,
  zaštita postojećih naloga i očuvanje baze pri nadogradnji.
- U završnoj verziji uspešno je izgrađen React klijent.
- U završnoj verziji su direktno pokrenuti Gunicorn, dva Nginx ulaza,
  PostgreSQL, Redis i worker procesi. Provereni su pravi WebSocket, dva
  origina, privatna obaveštenja, administratorski signal, PDF preuzimanje
  i lokalni SMTP prijem. Ova etapa sadrži istu serversku/proxy konfiguraciju.

## Obim provere izdvojene etape

Puna Docker izgradnja, browser E2E i stvarni rad na dva fizička računara
nisu ranije izvršeni. Ranije uspešne funkcionalne provere ne predstavljaju
novu nezavisnu runtime proveru ove izdvojene etape.
Provere izvršene 22. decembra 2026. za ovu etapu: React build, Python
sintaksa, parsiranje Compose YAML-a, usklađenost package.json/lock i
provera integriteta ZIP arhive. Backend runtime testovi nisu ponovljeni.
