# ProjekatDRS26

Platforma za razmenu planinarskih staza i uspona
(Distribuirani računarski sistemi 2026/2027).

## Struktura

| Putanja              | Sadržaj                          |
|----------------------|----------------------------------|
| `client/`            | React aplikacija (klijent)       |
| `engine/`            | Flask aplikacija (Engine)        |
| `docker-compose.yml` | PostgreSQL, Redis, Engine, worker i klijent |
| `.env.example`       | Primer podešavanja               |

## Potrebno

- Docker Desktop (pokrenut)
- Python, ista verzija na svim računarima u timu

## Pokretanje

U PowerShell-u, iz foldera projekta:

```powershell
copy .env.example .env      # samo prvi put
docker compose up -d db redis
docker compose ps
```

Sve je u redu kada servisi `db` i `redis` imaju status `healthy`.
Prvo pokretanje traje duže jer se preuzimaju slike.

## Provera veze

```powershell
docker compose exec db psql -U drs -d drs26 -c "select 1;"
docker compose exec redis sh -c 'REDISCLI_AUTH=$REDIS_PASSWORD redis-cli ping'
```

## Engine (Flask)

Baza i Redis moraju biti pokrenuti, a `.env` mora da sadrži i deo za Engine
iz `.env.example`.

```powershell
cd engine
python -m venv venv                                         # samo prvi put
.\venv\Scripts\python -m pip install -r requirements.txt     # prvi put i posle izmena
.\venv\Scripts\python run.py
```

Provera: http://127.0.0.1:5000/api/health treba da vrati `"status": "ok"`.

Testovi (iz foldera `engine`):

```powershell
.\venv\Scripts\python -m pytest
```

Opis svih testova: [docs/TEST_SPECIFIKACIJA.md](docs/TEST_SPECIFIKACIJA.md).

## Tabele u bazi i administrator

`.env` mora da sadrži `ADMIN_EMAIL` i `ADMIN_PASSWORD`. Komande se pokreću iz foldera `engine`.

```powershell
.\venv\Scripts\python -m flask --app app db upgrade     # pravi ili ažurira tabele
.\venv\Scripts\python seed.py                           # pravi administratora
```

Pregled tabela (iz korena projekta): `docker compose exec db psql -U drs -d drs26 -c "\dt"`

### Izmena modela

Folder `engine/migrations` je deo projekta i deli se sa celim timom.
`db init` se pokreće samo jednom, za ceo projekat.

1. Dogovorite se sa timom, da dvoje ne prave migraciju u isto vreme.
2. Izmenite model u `engine/app/models`.
3. `.\venv\Scripts\python -m flask --app app db migrate -m "kratak opis"`
4. Pregledajte novi fajl u `migrations/versions`.
5. `.\venv\Scripts\python -m flask --app app db upgrade`

## Worker (pozadinski procesi)

Baza i Redis moraju biti pokrenuti. Iz foldera `engine`, u posebnom prozoru:

```powershell
.\venv\Scripts\python -m worker
```

Provera, iz drugog prozora (takođe iz foldera `engine`):

```powershell
.\venv\Scripts\python -m worker.send_test
```

- `worker/dispatcher.py` preuzima poslove iz Redis reda `queue:jobs` i za svaki pokreće proces.
- `worker/scheduler.py` je trajni proces za periodične provere (podrazumevano na 30 minuta).
- Novi posao: napisati `handle(job_id, payload)` u `worker/jobs/`, dodati ga u `HANDLERS`,
  a iz Engine-a pozvati `enqueue("tip", {...})` iz `app/services/queue.py`.
- Posle izmene koda worker treba ponovo pokrenuti.

## Client (React)

Potreban je Node.js 22.22 ili noviji. Engine treba da radi u drugom prozoru.

```powershell
cd client
npm install        # prvi put i posle izmena package.json
npm run dev
```

Otvorite http://localhost:5173 (baš `localhost`, jer CORS dozvoljava samo tu adresu).
Početna stranica pokazuje da li rade Engine, baza, Redis i WebSocket.

Provera tipova i izgradnja: `npm run build`

Fajl `client/package-lock.json`, koji pravi `npm install`, deli se sa timom.

## Sve u Docker-u (bez ručnog pokretanja)

Ovo pokreće bazu, Redis, Engine, worker i klijent jednom komandom. Tabele i administrator se prave automatski.

```
docker compose up -d --build
docker compose ps
```

- Klijent: http://localhost:5173, Engine: http://localhost:5000/api/health
- Logovi: `docker compose logs -f engine` (ili `worker`, `client`, `migrate`)
- Posle promene koda: `docker compose up -d --build`
- Adresa Engine-a (`VITE_API_URL`) se ugrađuje u klijent pri izgradnji, pa se posle njene promene ponovo radi `--build`.
- Ne pokrećte istovremeno Docker verziju i ručno pokrenut Engine/klijent (zauzeti portovi). Za razvoj koristite `docker compose up -d db redis`.

## Test podaci (za razvoj i odbranu)

Prave 5 korisnika (2 autora, 3 planinara), 6 staza sa koordinatama vrhova, ocene, praćenja, komentare i prelaske.
Svi nalozi imaju lozinku `Demo1234!`, a e-mail adrese ispisuje skripta (npr. `ana@example.com`).

```
cd engine
python seed_demo.py                                   # ručno pokrenut Engine
docker compose exec engine python seed_demo.py        # Docker
```

Bezbedno je pokrenuti više puta. Za potpuno čist početak: `docker compose down -v`.

## Prognoza i upozorenja o nevremenu

- **Ruta:** `GET /api/trails/<id>/weather` (traži prijavu). Vraća trenutne uslove, satnu prognozu za 24 h i dnevnu za 3 dana, uz `stale` i `note` kada je prikazana rezervna kopija.
- **Izvor:** Open-Meteo (bez ključa), timeout 5 s.
- **Keš (Redis):** svež 30 min, rezervna kopija 6 h. **Circuit breaker:** posle 5 grešaka zaredom nema poziva 60 s, pa jedan probni poziv.
- **Upozorenja:** scheduler u workeru na svakih `SCHEDULER_INTERVAL_SECONDS` proverava staze koje neko prati. Pragovi: vetar `STORM_WIND_KMH` (60), padavine `STORM_PRECIPITATION_MM_H` (10) i grmljavina. Pratioci dobijaju zapis u `notifications` i Socket.IO događaj `storm:alert`. Isto upozorenje se za jednu stazu šalje najviše jednom na 24 h.
- **Promena podešavanja:** posle izmene `.env` pokrenite `docker compose up -d` (bez `--build`).

### Provera upozorenja uživo

Potrebni su test podaci (odeljak ispod) i pokrenut Engine.

1. U `.env` privremeno postavite `STORM_WIND_KMH=1` (posle probe vratite na 60) i pokrenite `docker compose up -d`.
2. U jednom prozoru: `cd engine`, pa `.\venv\Scripts\python listen_alerts.py ana@example.com`.
3. U drugom obrišite ključeve poslatih upozorenja i restartujte worker:
   ```
   docker compose exec redis sh -c 'redis-cli -a "$REDIS_PASSWORD" --scan --pattern "alert:*" | xargs -r redis-cli -a "$REDIS_PASSWORD" del'
   docker compose restart worker
   ```
4. U prvom prozoru treba da se ispiše `storm:alert` za svaku stazu koju Ana prati. Zapisi se vide sa: `docker compose exec db psql -U drs -d drs26 -c "select user_id, trail_id, type from notifications;"`.

## Zaustavljanje

```powershell
docker compose down         # podaci ostaju sačuvani
docker compose down -v      # briše i sve podatke
```

## Česti problemi

- **`port is already allocated`**: port je zauzet (npr. lokalno instaliran PostgreSQL).
  U `.env` promenite `POSTGRES_PORT` na `5433` ili `REDIS_PORT` na `6380`.
- **`error during connect` ili `failed to connect to the docker API`**: Docker Desktop nije pokrenut.
- **Promenjena lozinka baze ne važi**: lozinka se postavlja samo pri prvom pokretanju.
  Pokrenite `docker compose down -v`, pa ponovo `docker compose up -d` (briše podatke).
