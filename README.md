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
4. U prvom prozoru treba da se ispiše `storm:alert` za svaku stazu koju Ana prati, a ako je Ana prijavljena u pregledaču, tamo iskaču poruke. Zapisi se vide sa: `docker compose exec db psql -U drs -d drs26 -c "select user_id, trail_id, type from notifications;"`.

## Nalozi, uloge i administracija

### Uloge

| Uloga | Ko je dobija | Šta može |
|---|---|---|
| Planinar (`HIKER`) | svaki nov nalog posle registracije | pregled staza, ocene, komentari, dnevnik prelazaka, zahtev za ulogu autora |
| Autor (`AUTHOR`) | planinar kome admin odobri zahtev | sve što i planinar, plus dodavanje i izmena svojih staza |
| Administrator (`ADMIN`) | pravi ga `seed.py` iz `ADMIN_EMAIL` i `ADMIN_PASSWORD` | upravljanje korisnicima i zahtevima, brojači |

### Upotreba

1. **Registracija** (`/registracija`): sva polja su obavezna, lozinka ima najmanje 8 znakova. Posle registracije korisnik je odmah prijavljen.
2. **Prijava** (`/prijava`): posle 3 pogrešne lozinke zaredom nalog je zaključan 15 minuta. Token važi `JWT_ACCESS_TOKEN_HOURS` sati (podrazumevano 8). Bez prijave su dostupne samo početna, prijava i registracija.
3. **Profil** (`/profil`): izmena ličnih podataka, promena lozinke (uz trenutnu lozinku) i slika profila (JPG ili PNG, do 5 MB).
4. **Uloga autora**: planinar na profilu klikne **Postani autor**. Dok jedan zahtev čeka odluku, novi ne može da pošalje.
5. **Admin panel** (`/admin`, link vidi samo admin): brojači, zahtevi koji stižu uživo (bez osvežavanja), odobravanje ili odbijanje sa razlogom i brisanje korisnika. Odluka stiže korisniku imejlom.
6. **Odjava**: token odmah prestaje da važi i na serveru.

### Rute

| Ruta | Ko | Opis |
|---|---|---|
| `POST /api/auth/register` | svi | registracija, vraća `{token, user}` |
| `POST /api/auth/login` | svi | prijava, vraća `{token, user}`; 401 sa `attemptsLeft`, 429 `account_locked` |
| `POST /api/auth/logout` | prijavljen | token ide na crnu listu u Redis-u |
| `GET`, `PUT /api/users/me` | prijavljen | pregled i izmena profila (`currentPassword` + `newPassword` za lozinku) |
| `PUT /api/users/me/avatar` | prijavljen | slika profila (multipart polje `avatar`) |
| `GET /api/images/<id>` | svi | slika (za `<img src>`) |
| `POST /api/role-requests` | planinar | zahtev za ulogu autora |
| `GET /api/role-requests/me` | prijavljen | poslednji zahtev korisnika |
| `GET /api/admin/users`, `DELETE /api/admin/users/<id>` | admin | lista i brisanje korisnika (sa svim njihovim slikama) |
| `GET /api/admin/stats` | admin | brojači |
| `GET /api/admin/role-requests?status=PENDING` | admin | zahtevi (`PENDING`, `APPROVED`, `REJECTED`, `ALL`) |
| `POST /api/admin/role-requests/<id>/approve`, `/reject` | admin | odluka; za odbijanje `{"reason": "..."}` |

### Za članove tima

- **Provera prijave i uloge u ruti** (`app/services/auth.py`):
  ```python
  from ..services.auth import current_user, role_required

  @bp.post("/trails")
  @role_required(Role.AUTHOR)      # samo autor; @role_required() = bilo koji prijavljeni
  def create_trail():
      author = current_user()      # uloga se čita iz baze pri svakom zahtevu
  ```
- **Zaštićena stranica na klijentu** (`App.tsx`): `<Route element={<ProtectedRoute roles={['AUTHOR']} />}>`.
- **Događaji uživo na klijentu**: vezu otvara `SocketProvider` posle prijave i drži je dok je korisnik prijavljen. Stranica samo sluša svoj događaj, bez `connect`/`disconnect`:
  ```ts
  useSocketEvent<StormAlert>('storm:alert', (alert) => { ... })
  ```
- **Imejl**: `enqueue("send_email", {"to": ..., "subject": ..., "body": ...})`; šalje ga worker.
- **Slike**: `read_image_upload(file)` iz `app/services/images.py` proverava JPG/PNG do 5 MB.

### Imejl (Mailtrap)

Bez podešavanja imejl se samo ispisuje u prozoru workera, pa sve radi i bez naloga.
Za pravo slanje napravite besplatan nalog na mailtrap.io i iz **Email Testing → Inboxes → SMTP Settings** upišite u `.env`:

```
MAIL_SERVER=sandbox.smtp.mailtrap.io
MAIL_PORT=587
MAIL_USERNAME=...
MAIL_PASSWORD=...
```

Worker mora da radi (`.\venv\Scripts\python -m worker`). Posle izmene `.env` restartujte ga.

### Provera uživo

1. Pokrenite Engine, worker i klijent.
2. U jednom prozoru pregledača se prijavite kao admin i otvorite **Admin**.
3. U privatnom prozoru registrujte nov nalog i na **Profilu** kliknite **Postani autor**.
4. Zahtev se kod admina pojavljuje odmah. Posle odobravanja u prozoru workera (ili u Mailtrap-u) se vidi imejl, a korisnik posle osvežavanja profila ima ulogu autora.

## Dnevnik prelazaka, ocene, omiljene, praćenje i komentari

- **Prelazak** beleži svaki prijavljeni korisnik: datum, trajanje (u minutima), pređena distanca, vremenski uslovi i opciona slika. Menja ga i briše samo onaj ko ga je zabeležio.
- **Rekord staze** je najbrži prelazak među onima sa bar 95% dužine staze, da kraći pređeni put ne bi postao „najbrži“.
- **Ocena** (1–5): jedna po korisniku, može da se promeni; autor ne može da oceni svoju stazu.
- **Omiljene**: lista je na stranici **Omiljene**. Posle svake ocene ili izmene omiljenih brišu se keširane liste popularnih staza i top autora.
- **Praćenje**: pratilac dobija obaveštenja o novim prelascima i upozorenja o nevremenu za stazu.
- **Komentar** (naslov, tekst, opciona slika): autor staze dobija imejl preko worker-a, osim kada komentariše svoju stazu.

| Ruta | Ko | Opis |
|---|---|---|
| `GET /api/trails/<id>/hikes` | prijavljen | prelasci staze, `record` i `recordMinDistanceKm` |
| `POST /api/trails/<id>/hikes` | prijavljen | nov prelazak (`hikedOn`, `durationMinutes`, `distanceKm`, `weather`) |
| `GET /api/me/hikes` | prijavljen | moji prelasci |
| `PUT`, `DELETE /api/hikes/<id>` | vlasnik | izmena i brisanje (sa slikom) |
| `PUT /api/hikes/<id>/image` | vlasnik | slika prelaska (multipart polje `image`) |
| `PUT /api/trails/<id>/rating` | prijavljen, osim autora staze | ocena `{"value": 1-5}`; vraća `{rating, ratingAvg, ratingCount}` |
| `POST`, `DELETE /api/trails/<id>/favorite` | prijavljen | dodaj / ukloni iz omiljenih; vraća `{favorite, favoriteCount}` |
| `GET /api/me/favorites` | prijavljen | moje omiljene staze, poslednje dodate prve |
| `POST`, `DELETE /api/trails/<id>/follow` | prijavljen | prati / prestani da pratiš; vraća `{following}` |
| `GET`, `POST /api/trails/<id>/comments` | prijavljen | komentari (najnoviji prvi) i nov komentar (`title`, `text`) |
| `PUT /api/comments/<id>/image` | autor komentara | slika komentara (multipart polje `image`) |

## Obaveštenja uživo

Pratioci staze dobijaju zapis u tabeli `notifications` i Socket.IO događaj: `hike:new` kad neko zabeleži prelazak
(osim onome ko ga je zabeležio) i `storm:alert` kad se očekuje nevreme. Na klijentu poruka iskače na bilo kojoj
stranici, a broj nepročitanih stoji pored linka **Obaveštenja**.

| Ruta | Ko | Opis |
|---|---|---|
| `GET /api/notifications` | prijavljen | najnovijih 100 obaveštenja i `unreadCount` |
| `PATCH /api/notifications/<id>/read` | vlasnik | označava kao pročitano; tuđe vraća 404 |

Provera uživo (test podaci, Engine i klijent): prijavite se kao `ana@example.com`, a u privatnom prozoru kao
`petar@example.com`. Petar na stazi „Pančićev vrh sa Brzeća“ (Ana je prati) zabeleži prelazak, a Ani bez osvežavanja
iskače poruka.

## PDF izveštaj

Admin u panelu klikne **Napravi izveštaj**. Ruta samo dodaje posao `generate_report` u red, a PDF pravi worker, pa
stranica ostaje upotrebljiva. Kad je gotov, stiže događaj `report:ready` i dugme **Preuzmi PDF**. Sadržaj: 5 autora sa
najboljom prosečnom ocenom, masiv sa najviše prelazaka i ukupan broj prelazaka.

| Ruta | Ko | Opis |
|---|---|---|
| `POST /api/admin/reports` | admin | 202 i `{report}` sa stanjem `PENDING`; 503 ako red poslova ne radi |
| `GET /api/admin/reports/<id>` | admin | stanje: `PENDING`, `READY` ili `FAILED` |
| `GET /api/admin/reports/<id>/file` | admin | PDF; 409 dok nije spreman |

Biblioteka `reportlab` je nova: pokrenite `pip install -r requirements.txt`, a za Docker `docker compose up -d --build`.

## Zaustavljanje

```powershell
docker compose down         # podaci ostaju sačuvani
docker compose down -v      # briše i sve podatke
```

## Česti problemi

- **`ModuleNotFoundError: No module named 'reportlab'`**: posle preuzimanja izmena pokrenite `.\venv\Scripts\python -m pip install -r requirements.txt`.
- **„Izveštaj se priprema…“ ne prestaje**: worker nije pokrenut (`.\venv\Scripts\python -m worker`).
- **`port is already allocated`**: port je zauzet (npr. lokalno instaliran PostgreSQL).
  U `.env` promenite `POSTGRES_PORT` na `5433` ili `REDIS_PORT` na `6380`.
- **`error during connect` ili `failed to connect to the docker API`**: Docker Desktop nije pokrenut.
- **Rad bez Docker-a**: baza i Redis mogu biti i na internetu (npr. Neon i Upstash). U `.env` dodajte `DATABASE_URL=postgresql+psycopg://...` i `REDIS_URL=rediss://...`; oni imaju prednost nad `POSTGRES_*` i `REDIS_*`.
- **Promenjena lozinka baze ne važi**: lozinka se postavlja samo pri prvom pokretanju.
  Pokrenite `docker compose down -v`, pa ponovo `docker compose up -d` (briše podatke).
