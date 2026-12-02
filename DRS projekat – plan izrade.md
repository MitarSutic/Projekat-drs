# DRS projekat – plan izrade

Dec 1, 2026 · @Marko

Platforma za razmenu planinarskih staza i uspona gradi se kao React klijent, Flask Engine sa zasebnim worker procesom, PostgreSQL i Redis, sve u Docker kontejnerima. Izrada ide u 8 faza, a osnova je specifikacija „instrukcije\_projekat“ (2026/2027) i primeri sa vežbi.

## Zahtevi i bodovanje

Sistem ima četiri obavezne komponente (Client, Engine, baza, Redis), a svi bodovi se na kraju množe sa 0,9. Maksimum je zato 90 uz prisustvo na vežbama.

| Stavka ocenjivanja | Poeni | Faza u planu |
| --- | --- | --- |
| Funkcionalna aplikacija: Flask + baza | 51 | 1–5, 7 |
| Zaseban UI projekat koji komunicira sa Engine-om | 10 | 2–7, uporedo sa Engine-om |
| Keš baza (Redis) | 14 | 2, 6, 7 |
| Korišćenje procesa | 5 | 3, 6, 7 |
| Dokerizacija svih komponenti | 10 | 1, 8 |
| Pokretanje na više računara | 5 | 8 |
| Prisustvo na vežbama | do 5 | – |

Funkcionalne celine:

- **Autentifikacija:** JWT, blokada na 15 minuta posle 3 neuspešne prijave, odjava preko crne liste tokena.
- **Korisnici:** registracija, profil sa slikom, uloge planinar, autor i administrator. Zahtev za ulogu autora stiže adminu uživo, a odluka korisniku imejlom (uz razlog ako je odbijen).
- **Staze:** autor dodaje, menja i briše svoje staze. Ostali ih ocenjuju (1–5), komentarišu, dodaju u omiljene i prate.
- **Dnevnik prelazaka:** korisnik vodi svoje zapise, a stranica staze prikazuje prelaske i rekord. Pratioci dobijaju obaveštenje uživo.
- **Uslovi na vrhu:** trenutno stanje i prognoza za 3 dana, keš, rezervna kopija, circuit breaker i upozorenja o nevremenu.
- **Profil autora i izveštaji:** javna statistika autora, admin pregled i PDF izveštaj (top 5 autora, najposećeniji masiv, broj prelazaka).

Obavezna pravila: validacija na klijentu i serveru, heširane lozinke, ORM, PostgreSQL ili MySQL (ne SQLite), virtuelno okruženje, Vite ako je React i pripremljeni test podaci na odbrani. Javni deployment je opcion.

## Arhitektura

&#91;embedded content: arhitektura sistema · komponente i veze\]

Worker koristi isti kod i modele kao Engine, ali radi u posebnom kontejneru, pa imejl i PDF ne blokiraju HTTP zahteve. Događaje ka klijentu šalje kroz Redis (message queue u Flask-SocketIO), a Engine ih prosleđuje preko WebSocket-a.

## Tehnologije

Predlog se drži alata sa vežbi (Flask, Blueprint, SQLAlchemy, marshmallow, multiprocessing, Docker Compose) i dodaje samo ono što specifikacija traži.

| Deo | Izbor | Razlog |
| --- | --- | --- |
| Klijent | React, Vite, TypeScript, React Router | Vite je obavezan uz React |
| Pozivi i forme | axios, socket.io-client, react-hook-form + zod | JWT na jednom mestu, validacija formi |
| Engine | Python 3.12, Flask sa Blueprint modulima | primeri sa vežbi koriste 3.9, koji više nema podršku |
| Real-time | Flask-SocketIO, gunicorn sa gevent workerom (`-w 1`) | sobe po korisniku i slanje iz worker-a preko Redis-a |
| Autentifikacija | Flask-JWT-Extended, werkzeug heš lozinki | podržava crnu listu tokena |
| Baza | PostgreSQL, SQLAlchemy, Flask-Migrate | ORM je obavezan, a lako se prelazi na Neon ili Supabase |
| Validacija na serveru | marshmallow | korišćen na vežbi 2 |
| Procesi | multiprocessing u worker kontejneru, red poslova u Redis-u | jasno se vidi i objašnjava na odbrani |
| PDF | ReportLab sa DejaVu fontom | ispravan ispis slova č, ć, ž, š, đ |
| Imejl | smtplib, Mailtrap za razvoj | menja se samo konfiguracijom |
| Slike | tabela u bazi, JPG ili PNG do 5 MB | radi na više računara bez deljenog diska |
| Okruženje | venv, requirements.txt, `.env` | ključevi i adrese nisu u kodu |

Primer sa vežbe 6 koristi `flask-sock` (čisti WebSocket). Predlažem Flask-SocketIO, uz potvrdu asistenta da je prihvatljiv.

## Model podataka

Baza ima 12 tabela, sa korisnikom i stazom kao centralnim entitetima. Svaka tabela ima `id`, osim veznih, čiji je ključ par korisnik–staza.

| Tabela | Glavna polja | Pravila |
| --- | --- | --- |
| `users` | ime, prezime, email, password\_hash, datum rođenja, pol, država, ulica, broj, uloga, avatar\_id, created\_at | email jedinstven; uloga HIKER, AUTHOR ili ADMIN |
| `role_requests` | user\_id, status, razlog odbijanja, created\_at, decided\_at | najviše jedan zahtev na čekanju po korisniku |
| `trails` | author\_id, naziv, masiv, tip, dužina, uspon, najviša tačka, širina, dužina (geo), sezona, doba dana, trajanje, težina, veličina grupe, oprema, image\_id, 5 oznaka | koordinate obavezne i u dozvoljenom opsegu |
| `trail_steps` | trail\_id, redni broj, opis | opis rute po deonicama |
| `ratings` | user\_id, trail\_id, vrednost | 1–5, jedna ocena po korisniku, ne za svoju stazu |
| `favorites` | user\_id, trail\_id | bez duplikata |
| `follows` | user\_id, trail\_id | bez duplikata |
| `comments` | user\_id, trail\_id, naslov, tekst, image\_id, created\_at | slika opciona |
| `hike_logs` | user\_id, trail\_id, datum, trajanje u minutima, distanca, vremenski uslovi, image\_id | menja i briše samo vlasnik |
| `notifications` | user\_id, trail\_id, tip, poruka, pročitano, created\_at | tip NEW\_HIKE ili STORM |
| `images` | tip sadržaja, binarni podaci, created\_at | profil, staza, komentar, prelazak |
| `reports` | requested\_by, status, PDF sadržaj, created\_at | PENDING, READY ili FAILED |

Vrednosti sa ograničenim izborom (tip staze, težina, sezona, doba dana, uslovi) su enumeracije. Brisanje staze ili korisnika kaskadno briše povezane zapise.

## Redis, prognoza i pozadinski procesi

Svaki ključ ima TTL, osim reda poslova.

| Ključ | TTL | Nastaje i briše se |
| --- | --- | --- |
| `auth:fail:{email}` | 15 min | brojač; briše se posle uspešne prijave |
| `auth:lock:{email}` | 15 min | posle trećeg neuspeha |
| `jwt:blacklist:{jti}` | do isteka tokena | pri odjavi |
| `cache:trails:popular` | 5 min | briše se pri oceni, omiljenoj, novoj, izmenjenoj ili obrisanoj stazi |
| `cache:authors:top` | 10 min | briše se pri oceni, brisanju staze ili korisnika |
| `weather:fresh:{lat}:{lon}` | 30 min | koordinate na 2 decimale |
| `weather:stale:{lat}:{lon}` | 6 h | rezervna kopija |
| `cb:failures` | 5 min | uzastopne greške; uspeh ga briše |
| `cb:open` | 60 s | posle 5 grešaka |
| `cb:tripped` | 1 h | označava poluotvoreno stanje kad `cb:open` istekne; briše ga uspešan poziv |
| `cb:probe` | 10 s | `SET NX`, propušta samo jedan probni poziv |
| `alert:{trail_id}:{tip}` | 24 h | sprečava duplo upozorenje |
| `queue:jobs` | – | red poslova za imejl i PDF |

Pri promeni koordinata staze brišu se stari ključevi prognoze, ako ih ne koristi druga staza.

**Tok zahteva za prognozu**

1. Ako postoji svež ključ, Engine ga odmah vraća.
2. Ako je breaker otvoren, vraća rezervnu kopiju sa oznakom „možda nije aktuelno“. Bez kopije vraća poruku da prognoza nije dostupna.
3. Inače zove Open-Meteo sa timeout-om od 5 s: trenutna temperatura, vetar, padavine, vidljivost i naredna 3 dana.
4. Uspeh upisuje oba ključa i zatvara breaker. Greška povećava brojač i koristi rezervnu kopiju.
5. Neuspeo probni poziv ponovo otvara breaker.

Klijent prognozu učitava posebnim zahtevom, pa njen kvar ne utiče na ostatak stranice.

**Procesi u worker-u**

- **Dispečer** čeka posao iz `queue:jobs` i za svaki pokreće `multiprocessing.Process` (imejl ili PDF).
- **Scheduler** je trajni proces koji na svakih 30 minuta proverava staze sa bar jednim pratiocem, za naredna 24 sata.
- Pragovi su u konfiguraciji, npr. vetar preko 60 km/h, padavine preko 10 mm na sat ili kod grmljavine (95, 96, 99).
- Upozorenje sa nazivom staze i vrstom nevremena upisuje se u `notifications` i šalje pratiocima. Ako API nije dostupan, ciklus se preskače.

## API, događaji i ekrani

Sve rute su pod `/api` i traže JWT, osim registracije, prijave i čitanja slika. Ulogu Engine čita iz baze pri svakom zahtevu, pa promena uloge i brisanje naloga važe odmah.

| Modul | Rute | Ko |
| --- | --- | --- |
| Auth | `POST /auth/register`, `/auth/login`, `/auth/logout` | svi |
| Profil | `GET, PUT /users/me`; `PUT /users/me/avatar`; `POST /role-requests` | prijavljeni; zahtev šalje planinar |
| Admin | `GET /admin/users`, `/admin/stats`, `/admin/role-requests`; `DELETE /admin/users/{id}`; `POST /admin/role-requests/{id}/approve` i `/reject` | admin |
| Izveštaji | `POST /admin/reports`; `GET /admin/reports/{id}` | admin |
| Staze | `GET /trails`, `/trails/popular`, `/trails/{id}`; `POST /trails`; `PUT, DELETE /trails/{id}` | izmene samo autor te staze |
| Interakcije | `PUT /trails/{id}/rating`; `POST, DELETE /trails/{id}/favorite` i `/follow`; `GET, POST /trails/{id}/comments`; `GET /me/favorites` | planinar i autor |
| Dnevnik | `GET, POST /trails/{id}/hikes`; `GET /trails/{id}/record`; `GET /me/hikes`; `PUT, DELETE /hikes/{id}` | izmene samo vlasnik |
| Prognoza | `GET /trails/{id}/weather` | prijavljeni |
| Autori | `GET /authors/top`, `/authors/{id}` | prijavljeni |
| Obaveštenja i slike | `GET /notifications`; `PATCH /notifications/{id}/read`; `GET /images/{id}` | vlasnik; slike javno |

| WebSocket događaj | Prima | Okidač |
| --- | --- | --- |
| `role_request:new` | soba `admins` | novi zahtev za autora |
| `hike:new` | pratioci staze | zabeležen prelazak |
| `storm:alert` | pratioci staze | scheduler nađe nevreme |
| `report:ready` | admin koji je tražio | PDF je gotov |

| Ekran | Sadržaj |
| --- | --- |
| Prijava i registracija | forme sa validacijom i porukom o blokadi |
| Staze | lista, najpopularnije, top autori |
| Stranica staze | podaci, koraci, uslovi na vrhu, ocena, omiljene, praćenje, komentari, prelasci i rekord |
| Forma staze | dodavanje i izmena (autor) |
| Moj profil | podaci, slika, zahtev za autora |
| Moj dnevnik i omiljene | pregled, izmena i brisanje zapisa; lista omiljenih |
| Profil autora | podaci, datum pridruživanja, broj staza, prosečna ocena, najviši osvojen vrh, lista staza |
| Obaveštenja | lista i iskačuće poruke u realnom vremenu |
| Admin | korisnici, zahtevi uživo, brojači, PDF izveštaj |

## Struktura projekta

Jedan repozitorijum sa dva odvojena projekta, `client` i `engine`. U Engine-u rute samo primaju zahtev, a logika je u servisima koje koristi i worker.

```
DRS-projekat/
├── client/
│   ├── src/
│   │   ├── api/          pozivi ka Engine-u
│   │   ├── auth/         JWT, zaštićene rute
│   │   ├── socket/       WebSocket veza i događaji
│   │   ├── features/     auth, trails, hikes, profile, admin
│   │   ├── components/   zajedničke komponente
│   │   └── types/
│   ├── Dockerfile
│   └── nginx.conf
├── engine/
│   ├── app/
│   │   ├── __init__.py   create_app()
│   │   ├── config.py
│   │   ├── extensions.py db, jwt, socketio, redis
│   │   ├── models/
│   │   ├── schemas/      validacija
│   │   ├── api/          Blueprint po modulu
│   │   ├── services/     cache, weather, breaker, mail, report
│   │   └── sockets/
│   ├── worker/           dispatcher.py, scheduler.py, jobs/
│   ├── migrations/
│   ├── tests/
│   ├── seed.py
│   ├── requirements.txt
│   └── Dockerfile        koristi ga i worker
├── deploy/               compose fajlovi po računaru
├── docker-compose.yml    sve na jednom računaru
├── .env.example
└── README.md
```

## Faze izrade

Svaka faza daje deo koji radi od ekrana do baze, a sledeća počinje tek kad prođe provera. Docker se uvodi odmah, da dokerizacija ne ostane za kraj.

| Faza | Šta se radi | Gotovo kada |
| --- | --- | --- |
| 1. Kostur | repozitorijum, venv, Flask i React projekti, Postgres i Redis u Compose-u, modeli i migracije | `docker compose up` podiže bazu i Redis, a klijent dobija odgovor od Engine-a |
| 2. Nalozi | registracija, prijava, JWT, blokada, odjava, profil i slika | četvrta prijava posle 3 greške je odbijena; token posle odjave ne važi |
| 3. Admin i uloge | korisnici, brisanje, zahtevi, WebSocket, worker i imejl | admin vidi zahtev bez osvežavanja; imejl o odluci stiže |
| 4. Staze | dodavanje, izmena, brisanje, lista, detalji, slika | tuđu stazu nije moguće izmeniti ni direktnim API pozivom |
| 5. Interakcije | ocene, omiljene, praćenje, komentari, dnevnik, rekord, profil autora | autor dobija imejl o komentaru; pratilac uživo vidi nov prelazak |
| 6. Prognoza | Open-Meteo, keš, circuit breaker, scheduler, upozorenja | uz pogrešan URL API-ja stranica radi, breaker se otvara i vraća rezervnu kopiju |
| 7. Keš i izveštaj | popularne staze, top autori, invalidacija, admin brojači, PDF | nova ocena odmah menja listu; PDF se pravi bez blokiranja aplikacije |
| 8. Isporuka | svi kontejneri, više računara, seed podaci, README, proba odbrane | čist računar pokreće sistem po uputstvu |

Testovi (pytest) pokrivaju bar prijavu, dozvole, rekord i prelaze circuit breaker-a. Opcioni javni deployment dolazi posle faze 8.

## Više računara i odbrana

Predlog je podela na dva računara u istoj mreži, sa trećim ako je dostupan.

| Računar | Kontejneri | Otvoreni portovi |
| --- | --- | --- |
| A | PostgreSQL, Redis | 5432, 6379 (uz lozinke) |
| B | Engine, worker | 5000 |
| C ili B | Client (Nginx) | 80 |

Adrese se zadaju u `.env`. Klijent adresu Engine-a dobija pri build-u (`VITE_API_URL`), pa se posle promene adrese ponovo gradi. CORS dozvoljava samo adresu klijenta. Windows firewall mora da propusti navedene portove.

Priprema za odbranu:

- [ ] Seed: 1 admin, 3 autora, 5 planinara, desetak staza sa stvarnim koordinatama, prelasci, ocene i komentari
- [ ] Interval scheduler-a spušten na 1 minut i nizak prag vetra, da se upozorenje pokaže uživo
- [ ] Pogrešan URL vremenskog API-ja pripremljen za prikaz circuit breaker-a
- [ ] Mailtrap sanduče otvoreno za prikaz imejlova
- [ ] Proba na više računara unapred, u mreži koja će se koristiti

## Otvorena pitanja

Specifikacija ovo ne propisuje do kraja. Plan koristi predloženu odluku dok se ne potvrdi drugačije.

| Pitanje | Predložena odluka |
| --- | --- |
| Lozinka nije među poljima za registraciju, a potrebna je za prijavu | dodaje se, najmanje 8 znakova |
| Kako nastaje administrator? | kroz `seed.py` |
| Da li se blokada vezuje za email ili IP adresu? | za email |
| Da li je „vreme prelaska“ trajanje ili doba dana? | trajanje u satima i minutima |
| Kraći pređeni put bi lako postao rekord | računaju se prelasci sa bar 95% dužine staze (proveriti sa asistentom) |
| Po čemu je staza popularna? | po prosečnoj oceni, zatim broju omiljenih |
| Ko ulazi u top 5 autora? | autori sa bar jednom ocenom, po proseku svih ocena njihovih staza |
| Šta se dešava sa sadržajem obrisanog korisnika? | briše se zajedno sa nalogom |
| Da li je Socket.IO prihvatljiv kao WebSocket? | da, uz potvrdu asistenta |
| Da li „više računara“ znači fizičke računare? | planira se sa fizičkim, potvrditi sa asistentom |

Od tebe još trebaju rok za predaju, broj članova tima i izbor React ili Angular (plan pretpostavlja React). U folderu nema vežbe 5, pa je proveri ako postoji.

## Podela posla na četvoro

Kostur je gotov (faza 1). Preostalih sedam faza deli se na četiri celine po funkcionalnostima, da svako radi u svojim fajlovima i da se izmene retko sudaraju. Imena članova se upisuju u prvu kolonu.

| Član | Celina | Faze | Šta radi | Zavisi od |
| --- | --- | --- | --- | --- |
| 1 | Nalozi i administracija | 2, 3 | registracija, prijava, JWT, blokada posle 3 greške, odjava, profil i slika; pomoćnici za proveru prijave i uloge koje svi koriste; admin panel, zahtevi za autora uživo i imejl o odluci | kostur |
| 2 | Staze i keš | 4, deo 7 | dodavanje, izmena i brisanje staza, slika, lista, detalji, popularne staze i top autori sa kešom i invalidacijom | prijava (član 1) |
| 3 | Prelasci, interakcije i izveštaj | 5, deo 7 | ocene, omiljene, praćenje, komentari, dnevnik, rekord staze, profil autora, obaveštenja, događaj `hike:new` i PDF izveštaj | prijava, staze |
| 4 (autor kostura) | Uslovi na vrhu i isporuka | 6, 8 | Open-Meteo, keš sa rezervnom kopijom, circuit breaker, scheduler, upozorenja o nevremenu i događaj `storm:alert`; Docker za Engine, worker i klijent, rad na više računara, test podaci, uputstvo i proba odbrane | kostur; tabela `follows` već postoji, pa ne čeka člana 3 |

Autor kostura je član 4. Njegova celina je zahtevna (prognoza), ali ne zavisi od prijave, pa može odmah da počne, a on najbolje poznaje worker i Redis.

### Redosled

1. **Prvi talas:** član 1 radi prijavu i pomoćnike za uloge i što pre ih spaja u `main`. Ostali rade delove koji ne traže prijavu: član 2 formu i listu staza, član 3 ekrane i API za ocene i dnevnik, član 4 servis prognoze i Docker.
2. **Drugi talas:** kada prijava radi, svi povezuju svoje delove sa njom i rade preostale funkcije.
3. **Treći talas:** zajednička proba celog sistema, ispravke, test podaci i priprema odbrane.

### Dogovori koji sprečavaju sudare

- **Fajlovi:** svaki API modul i svaka stranica ima jednog vlasnika, a zajednički fajlovi su `App.tsx`, `Layout.tsx`, `types/index.ts` i `models/`.
- **Migracije:** u istom trenutku samo jedan član pravi migraciju. Pre toga povuče najnovije izmene, a posle spajanja javi ostalima.
- **Grane:** svako radi na svojoj grani, a u `main` spaja preko pull request-a koji neko drugi pregleda.
- **Format odgovora:** greške uvek preko `ApiError`, a nazivi polja u JSON-u moraju da se poklapaju sa `types/index.ts`.
- **Dnevni dogovor:** kratko javljanje ko je šta završio i ko je na čemu blokiran.
