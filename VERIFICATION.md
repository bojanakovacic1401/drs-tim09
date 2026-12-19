# Provere verzije od 80%

Provere su izvršene 18. decembra 2026.

- Kompletna zbirka od 34 testa je prošla uz stvarni PostgreSQL i Redis.
- React klijent je uspešno izgrađen komandom npm run build.
- Stvarni Open-Meteo odgovor je preuzet i validiran za koordinate probne staze.
- Baza je inicijalizovana kodom iz 60%, pa nadograđena kodom iz 80%. Ranije
  kreiran korisnik je ostao sačuvan, a nove tabele su dodate.
- Zaseban weather_worker je pročitao kontrolisanu prognozu iz keša, sačuvao
  tri vrste upozorenja i preko Redis-a poslao signale Engine procesu.
  Prijavljeni Socket.IO klijent je primio signale i učitao sačuvane poruke.
  Ponovljeni ciklus nije kreirao duplikate.
- Zaseban report_worker je obradio posao u SQL bazi. PDF je zatim preuzet
  preko HTTP endpointa uz administratorski JWT.
- Generisani PDF je renderovan i vizuelno pregledan. Proveren je i primer sa
  maksimalno dugim imenima, koji se pravilno rasporedio na dve strane.
- Compose YAML je parsiran i proverene su zavisnosti novih worker servisa.

Docker nije dostupan u ovom okruženju, pa puna izgradnja i pokretanje Docker
Compose paketa nisu izvršeni. Testovi i provere procesa izvršeni su neposredno
u radnom okruženju. Vremenski scenariji grešaka i nevremena u testovima koriste
kontrolisane odgovore servisa.
