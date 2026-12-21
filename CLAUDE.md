# Kontekst projekta (za AI asistente i članove tima)

Platforma za deljenje planinarskih staza i prelazaka (DRS 2026/2027).
Tim od 4 člana. Jezik korisničkog teksta, poruka grešaka i komentara u kodu je srpski.
Imena promenljivih, funkcija i fajlova su na engleskom.

## Arhitektura

- `client/`: React 19 + TypeScript + Vite (port 5173). Sve ide kroz `src/api/client.ts`.
- `engine/`: Flask API + Socket.IO (port 5000). SQLAlchemy modeli, Flask-Migrate migracije.
- `engine/worker/`: poseban proces. Dispečer uzima poslove iz Redis liste `queue:jobs` (po jedan
  `multiprocessing.Process` po poslu) i trajni scheduler za periodične poslove.
- PostgreSQL 17 i Redis 7 (Docker). Sve se podiže iz `docker-compose.yml`.
- Engine i worker dele isti kod (`engine/`), ali su zasebni procesi. Poruke ka klijentima
  worker šalje preko Socket.IO sa Redis redom poruka (soba `user:<id>`).

  sve stranice osim početne, prijave i registracije traže prijavu (App.tsx, ProtectedRoute)

## Pokretanje

- Razvoj: `docker compose up -d db redis`, pa Engine (`cd engine; python run.py`) i klijent
  (`cd client; npm.cmd run dev`) ručno.
- Sve u Docker-u: `docker compose up -d --build` (migracije i admin se prave automatski).
- Promena `.env`: `docker compose up -d` (bez `--build`); `VITE_API_URL` traži `--build client`.
- `.env` pravi svako za sebe iz `.env.example` i NIKADA se ne commit-uje.
- Test podaci: `python seed_demo.py` (lozinka svih naloga `Demo1234!`).
- Detalji i česti problemi: `README.md`.

## Testovi (obavezno pre commit-a)

```
cd engine
.\venv\Scripts\python -m pytest
```

- Testovi ne smeju da traže pravu bazu, Redis ili internet: koristite lažne objekte
  (vidi `docs/TEST_SPECIFIKACIJA.md`). Nov kod dobija test; u specifikaciji se ažurira tabela.
- Klijent: `npm.cmd run typecheck` i `npm.cmd run build` moraju da prolaze.

tests/conftest.py u svim testovima zamenjuje Redis za prijavu lažnim, pa testovi sa tokenom rade bez pravog Redis-a.

## Pravila koja su već dogovorena (ne menjati bez dogovora u timu)

- **Format greške** API-ja: `{"error": {"code", "message", "details?"}}`. Rute bacaju
  `ApiError(status, code, message)` iz `app/errors.py`.
- **Rute** su u `engine/app/api/<modul>.py`; svaki modul ima svoj `bp`. Nove module dodajte
  u `MODULES` u `app/api/__init__.py`. Svaki član radi u svojim fajlovima da bi se izbegli konflikti.
- **Modeli** su u `engine/app/models/`. Svaka izmena modela traži novu migraciju:
  `flask db migrate -m "opis"`, pa pregled generisanog fajla, pa `flask db upgrade`.
  Migracije se commit-uju. `db init` se ne ponavlja.
- **Enumeracije** su u `models/enums.py` (čuvaju se kao tekst uz CHECK ograničenje).
- **Konfiguracija** samo iz promenljivih okruženja (`app/config.py`); nema tajni u kodu.
- **Redis ključevi** (ne izmišljati nove nazive za isto):
  `auth:fail:{email}`, `auth:lock:{email}`, `jwt:blacklist:{jti}`, `cache:trails:popular`,
  `cache:authors:top`, `weather:fresh:{lat}:{lon}`, `weather:stale:{lat}:{lon}`,
  `cb:failures`, `cb:open`, `cb:tripped`, `cb:probe`, `alert:{trail_id}:{type}`, `queue:jobs`.
- **Socket.IO**: klijent šalje JWT u `auth.token`; server ga stavlja u sobu `user:<id>`
  (`app/sockets/__init__.py`). Događaji: `storm:alert` (pratiocima staze),
  `role_request:new` (svakom adminu, nov zahtev za ulogu autora), `hike:new` (pratiocima staze, osim
  onome ko je zabeležio prelazak), `report:ready` (adminu koji je tražio PDF izveštaj).
  Na klijentu vezu otvara i zatvara samo `SocketProvider` (posle prijave, sa tokenom; pri odjavi je
  prekida). Stranice ne zovu `connect`/`disconnect`, nego slušaju događaj sa `useSocketEvent(ime, fn)`.
  `hike:new` i `storm:alert` sluša samo `NotificationsProvider`; listu i broj nepročitanih stranice
  čitaju sa `useNotifications()`.
- **Dugotrajni ili spoljni poslovi** (izveštaji, PDF, slanje) idu u worker preko
  `app.services.queue.enqueue(tip, payload)` i nova funkcija se upisuje u `worker/jobs/__init__.py`
  (`HANDLERS`). Ruta ne čeka završetak posla.
  **Imejl**: `enqueue("send_email", {"to", "subject", "body"})`. Podešavanja su `MAIL_*` u `.env`;
  bez `MAIL_SERVER` imejl se samo ispisuje u log worker-a.
  **PDF izveštaj**: posao `generate_report` (`{"reportId"}`) pravi PDF u `services/reports.py` i upisuje ga
  u tabelu `reports`; font za č, ć, đ je u `app/assets/fonts/`.
- **Slike**: proverava ih `read_image_upload(file)` iz `app/services/images.py` (samo JPG/PNG do 5 MB,
  tip po sadržaju fajla). Čitanje: `GET /api/images/<id>`, javno.
- **Spoljni servisi** (Open-Meteo): uvek sa timeout-om, preko circuit breaker-a (`services/circuit_breaker.py`),
  sa rezervnom kopijom u kešu.
- **Windows**: worker mora da radi sa `spawn` (ne oslanjati se na `fork`); kod procesa ide
  iza `if __name__ == "__main__"`. U PowerShell-u koristiti `npm.cmd`.
- Ime Docker projekta je `drs26`. Lozinke baze i Redis-a važe od prvog pravljenja volumena
  (`docker compose down -v` ih resetuje i briše podatke).
  - **Prijava i uloge**: rute koje traže prijavu koriste `@role_required()` iz `app/services/auth.py`,
    a rute za određenu ulogu `@role_required(Role.AUTHOR)` (ili `Role.ADMIN`). Prijavljeni korisnik se
    dobija sa `current_user()`; uloga se čita iz baze pri svakom zahtevu. Odgovor prijave i registracije
    je `{token, user}`.

- **Keš lista** (`cache:trails:popular` 5 min, `cache:authors:top` 10 min): posle svake izmene koja
  menja ocene, omiljene ili staze (nova/promenjena ocena, dodata/uklonjena omiljena, nova, izmenjena ili
  obrisana staza) pozvati `invalidate_lists()` iz `app/services/trail_cache.py`, posle commit-a.
  Top 5 autora za PDF: `top_authors(5)` iz `app/services/trails.py`.

## Šta ne raditi

- Ne commit-ovati `.env`, `venv/`, `node_modules/`, `dist/`.
- Ne menjati zajedničke fajlove (`extensions.py`, `errors.py`, `config.py`, `docker-compose.yml`,
  `app/__init__.py`) bez najave timu; ako morate, mala promena i poseban commit.
- Ne pisati sirove SQL upite sa spajanjem teksta; koristiti SQLAlchemy.
- Ne praviti nove Redis ključeve, tipove poruka ili formate grešaka mimo gornjih pravila.
- Ne pretpostavljati da radi: pokrenuti testove i proveriti.

## Ko radi šta

Dopunite tabelu (ime člana, cela, glavni fajlovi):

| Član        | Celina                                       | Glavni fajlovi                                                                                      |
| ----------- | -------------------------------------------- | --------------------------------------------------------------------------------------------------- |
| Mitar Sutic | Prijava, nalozi, uloge                       | `api/auth.py`, `api/users.py`, `api/role_requests.py`, `api/admin.py`                               |
| Mihailo Vlačić | Staze, keš lista, profil autora           | `api/trails.py`, `api/authors.py`, `services/trails.py`, `services/trail_cache.py`, `schemas/trail.py`, `features/trails/`, `features/authors/` |
| Luka Milivojevic | Interakcije, prelazi, obaveštenja, izveštaji | `api/interactions.py`, `api/hikes.py`, `api/notifications.py`, `api/reports.py`, `services/notifications.py`, `services/reports.py`, `worker/jobs/generate_report.py`, `schemas/hike.py`, `schemas/comment.py`, `schemas/rating.py`, `features/hikes/`, `features/interactions/`, `features/notifications/`, `features/reports/` |
| (upisati)   | Prognoza, nevreme, Docker, test podaci       | `api/weather.py`, `services/weather*.py`, `services/storm.py`, `docker-compose.yml`, `seed_demo.py` |
