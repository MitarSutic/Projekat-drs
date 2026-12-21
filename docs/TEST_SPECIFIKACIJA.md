# Test specifikacija

Automatski testovi Engine-a. Svi se pokreću jednom komandom iz foldera `engine`:

```
.\venv\Scripts\python -m pytest            # svi testovi (193)
.\venv\Scripts\python -m pytest tests/test_storm.py -v   # jedan fajl, sa imenima
```

Testovi ne traže pokrenute servise: baza, Redis, Open-Meteo i Socket.IO su zamenjeni
lažnim (test dvojnicima), pa rade bez interneta i bez Dockera.

## Pregled

| Fajl | Oblast | Broj testova |
|---|---|---|
| `tests/test_health.py` | Provera stanja sistema i format grešaka | 3 |
| `tests/test_models.py` | Modeli baze i lozinke | 4 |
| `tests/test_worker.py` | Red poslova i worker | 3 |
| `tests/test_weather.py` | Open-Meteo klijent, keš, circuit breaker, servis prognoze | 17 |
| `tests/test_weather_api.py` | Ruta `GET /api/trails/<id>/weather` | 5 |
| `tests/test_storm.py` | Upozorenja o nevremenu | 12 |
| `tests/test_auth.py` | Registracija, prijava, blokada, odjava, uloge | 17 |
| `tests/test_users.py` | Profil, slika profila, čitanje slika | 14 |
| `tests/test_role_requests.py` | Zahtev za autora, odluka admina, imejl | 12 |
| `tests/test_admin.py` | Admin: korisnici, brisanje, statistika | 8 |
| `tests/test_trails.py` | Staze, keš popularnih staza i top autora, profil autora | 31 |
| `tests/test_hikes.py` | Dnevnik prelazaka i rekord staze | 20 |
| `tests/test_interactions.py` | Ocene, omiljene, praćenje staze, komentari i imejl autoru | 26 |
| `tests/test_notifications.py` | Lista obaveštenja, čitanje, obaveštavanje pratilaca | 7 |
| `tests/test_reports.py` | PDF izveštaj: rute, posao u worker-u, PDF | 14 |
| | **Ukupno** | **193** |

Dodatno, `smoke_test.py` je ručna provera sa pravom bazom i Redis-om (pokrenut Docker).

## Korišćeni lažni objekti

| Objekat | Gde | Šta zamenjuje |
|---|---|---|
| `FakeRedis` | `test_weather.py`, `test_worker.py` | Redis. U `test_weather.py` ima ručni sat (`now`), pa se istek ključeva proverava bez čekanja. |
| `FakeResponse` / `http_get` | `test_weather.py` | HTTP odgovor Open-Meteo-a (status, JSON). |
| `make_fetcher` | `test_weather.py` | Funkciju koja zove API; vraća zadate odgovore ili greške i broji pozive. |
| `monkeypatch` | više fajlova | Zamena funkcija (`check_database`, `load_summit`, `get_conditions`...). |
| `FakeAuthRedis` | `conftest.py` (svi testovi) | Redis za prijavu i crnu listu tokena. Ima ručni sat (`now`) za istek blokade. |
| `FakeUsers` | `test_auth.py`, `test_users.py` | Tabelu korisnika (`find_user_by_email`, `save_user`, `load_user`). |
| `World` | `test_role_requests.py` | Korisnike, zahteve, događaje ka adminima i red poslova (`enqueue`). |
| `FakeSMTP` | `test_role_requests.py` | SMTP server; pamti poslate imejlove. |
| `World` (staze) | `test_trails.py` | Staze u memoriji (`load_trail`, `save_new_trail`, `save_trail`, `delete_trail`, `replace_trail_image`, `search_trails`); pamti šta bi otišlo u bazu. |
| `World` (prelasci) | `test_hikes.py` | Korisnike, staze i prelaske u memoriji; pamti obrisane zapise, slike i prelaske o kojima su obavešteni pratioci. |
| `World` (interakcije) | `test_interactions.py` | Ocene, omiljene, praćenja, komentare, red poslova (`enqueue`) i brisanje keširanih lista. |
| `World` (obaveštenja) | `test_notifications.py` | Pratioce, obaveštenja i slanje događaja (`socketio.emit`). |
| `World` (izveštaji) | `test_reports.py` | Izveštaje, red poslova, podatke za PDF i slanje događaja. |
| `Recorder` | `test_storm.py` | Upis obaveštenja i slanje događaja; pamti šta je poslato. |

## test_health.py: stanje sistema

| Test | Proverava | Očekivano |
|---|---|---|
| `test_health_ok` | Baza i Redis rade | `GET /api/health` vraća 200 i `status: ok` |
| `test_health_reports_unavailable_service` | Redis ne radi | 503, servis `redis` je `unavailable`, `database` je `ok` |
| `test_unknown_route_uses_common_error_format` | Nepostojeća putanja | 404 u zajedničkom obliku `{"error": {"code": "not_found", ...}}` |

## test_models.py: baza i korisnik

| Test | Proverava | Očekivano |
|---|---|---|
| `test_all_tables_are_defined` | Spisak tabela | Tačno 12 tabela iz specifikacije, nijedna višak ili manjak |
| `test_tables_compile_for_postgresql` | SQL za PostgreSQL | Sve tabele se prevode u `CREATE TABLE` bez greške |
| `test_password_is_hashed` | Lozinka | Čuva se heš, ne tekst; ispravna lozinka prolazi, pogrešna ne |
| `test_email_is_normalized` | E-mail | Razmaci se brišu, slova postaju mala |

## test_worker.py: red poslova

| Test | Proverava | Očekivano |
|---|---|---|
| `test_enqueue_adds_job_to_queue` | `enqueue` | Posao se upisuje u `queue:jobs` sa `id`, `type` i `payload` |
| `test_ping_job_saves_result` | Posao `ping` | Rezultat se upisuje u Redis pod ključem posla |
| `test_unknown_job_type_is_rejected` | Nepoznat tip | Podiže se `ValueError` |

## test_weather.py: prognoza

### Klijent za Open-Meteo

| Test | Proverava | Očekivano |
|---|---|---|
| `test_parse_forecast_extracts_values` | Čitanje odgovora | Trenutni uslovi, 24 sata i 3 dana prognoze |
| `test_fetch_forecast_uses_timeout_and_coordinates` | Parametri poziva | Timeout 5 s, prosleđene koordinate, `forecast_days=3` |
| `test_fetch_forecast_wraps_errors` (2 slučaja) | HTTP 500 i odgovor bez očekivanih polja | `WeatherError` |
| `test_fetch_forecast_wraps_timeout` | Predugo čekanje | `WeatherError` |

### Keš

| Test | Proverava | Očekivano |
|---|---|---|
| `test_cache_keys_round_coordinates` | Ključevi | Koordinate se zaokružuju na 2 decimale: bliske tačke dele ključ, udaljene ne |
| `test_fresh_expires_but_stale_remains` | Rokovi | Svež unos nestaje posle 30 min, rezervni posle 6 h |
| `test_invalidate_removes_both_copies` | Brisanje | Nestaju i svež i rezervni unos |

### Circuit breaker

| Test | Proverava | Očekivano |
|---|---|---|
| `test_breaker_opens_after_five_failures` | Otvaranje | Prve 4 greške propuštaju pozive, 5. otvara breaker |
| `test_breaker_allows_single_probe_after_open_period` | Poluotvoreno stanje | Posle 60 s tačno jedan probni poziv; drugi istovremeni je odbijen |
| `test_failed_probe_reopens_and_success_closes` | Ishod probe | Neuspeh ponovo otvara, uspeh zatvara breaker |
| `test_success_resets_failure_count` | Brojač | Uspeh poništava prethodne greške |

### Servis `get_conditions`

| Test | Proverava | Očekivano |
|---|---|---|
| `test_second_call_is_served_from_cache` | Keš | Drugi poziv ne zove API, `stale` je `false` |
| `test_api_failure_falls_back_to_stale_copy` | Rezervna kopija | API ne radi, svež keš istekao: vraća se rezervna kopija, `stale: true`, napomena „nisu aktuelni“ |
| `test_no_data_at_all_raises_unavailable` | Bez ikakvih podataka | `WeatherUnavailable` |
| `test_open_breaker_stops_api_calls` | Zaštita API-ja | Posle 5 grešaka šesti poziv ne stiže do API-ja |
| `test_recovery_after_open_period` | Oporavak | Posle 60 s probni poziv uspeva i breaker je zatvoren |

## test_weather_api.py: ruta prognoze

| Test | Proverava | Očekivano |
|---|---|---|
| `test_requires_login` | Poziv bez tokena | 401 |
| `test_returns_conditions_for_summit` | Uspešan odgovor | 200, `trail_id`, koordinate vrha, prognoza, `stale: false` |
| `test_stale_copy_is_marked` | Rezervna kopija | `stale: true` i napomena u odgovoru |
| `test_unknown_trail_is_404` | Nepostojeća staza | 404, kod `trail_not_found` |
| `test_no_data_is_503` | Nema nikakvih podataka | 503, kod `weather_unavailable` |

## test_storm.py: upozorenja o nevremenu

### Pragovi

| Test | Proverava | Očekivano |
|---|---|---|
| `test_calm_weather_has_no_reasons` | Mirno vreme | Nema razloga |
| `test_each_threshold_is_detected` | Vetar, padavine, grmljavina | Svaki uslov daje svoj razlog |
| `test_values_at_threshold_are_not_storm` | Tačno na pragu (60 km/h, 10 mm/h) | Nije nevreme (prag je „iznad“) |
| `test_custom_thresholds_are_respected` | Pragovi iz `.env` | Niži prag detektuje vetar od 45 km/h |

### Ciklus provere

| Test | Proverava | Očekivano |
|---|---|---|
| `test_storm_creates_notifications_and_pushes_to_followers` | Nevreme na praćenoj stazi | Jedno obaveštenje po stazi, događaj ide svakom pratiocu |
| `test_calm_weather_sends_nothing` | Mirno vreme | Ništa se ne šalje |
| `test_same_alert_is_not_repeated_within_24h` | Duplikati | Isto upozorenje se ne ponavlja 24 h, posle toga ponovo ide |
| `test_stale_data_does_not_trigger_alerts` | Stari podaci | Nema upozorenja na osnovu rezervne kopije |
| `test_unavailable_forecast_is_skipped` | Nema prognoze | Staza se preskače, ciklus ne pada |
| `test_failed_save_allows_retry_in_next_cycle` | Greška upisa u bazu | Oznaka „poslato“ se briše, sledeći ciklus pokušava ponovo |
| `test_push_failure_does_not_stop_other_followers` | Greška slanja jednom korisniku | Ostali pratioci svejedno dobijaju događaj |

### Satna prognoza

| Test | Proverava | Očekivano |
|---|---|---|
| `test_hourly_forecast_starts_at_current_hour` | Prozor od 24 h | Počinje od tekućeg sata, ne od ponoći |

## test_auth.py: nalozi i uloge

### Registracija

| Test | Proverava | Očekivano |
|---|---|---|
| `test_register_creates_hiker_and_returns_token` | Uspešna registracija | 201, token, uloga `HIKER`, razmaci obrisani, email malim slovima, lozinka heširana i nije u odgovoru |
| `test_register_ignores_role_from_request` | Pokušaj da se pošalje `role: ADMIN` | Nalog je ipak `HIKER` |
| `test_register_validates_fields` | Neispravni podaci | 422 sa greškom za svako loše polje (`firstName`, `email`, `password`, `gender`, `birthDate`) |
| `test_register_rejects_taken_email` | Postojeći email | 409, kod `email_taken` |

### Prijava i blokada

| Test | Proverava | Očekivano |
|---|---|---|
| `test_login_returns_token_and_user` | Ispravna prijava (email sa razmacima i velikim slovima) | 200, token i korisnik |
| `test_wrong_password_reports_attempts_left` | Pogrešna lozinka | 401, `invalid_credentials`, `attemptsLeft: 2` |
| `test_unknown_email_gets_same_answer` | Nepostojeći email | Isti odgovor kao za pogrešnu lozinku |
| `test_third_failure_locks_account_for_15_minutes` | 3 greške zaredom | Treća vraća 429; četvrta (i sa ispravnom lozinkom) 429 `account_locked`; posle 15 min prijava prolazi |
| `test_successful_login_resets_failures` | Uspešna prijava posle grešaka | Brojač grešaka kreće od nule |
| `test_login_rejects_too_long_input` | Email ili lozinka duži od 255 znakova | 422 za oba polja |
| `test_token_is_valid_for_8_hours_by_default` | Trajanje tokena bez `JWT_ACCESS_TOKEN_HOURS` | Token važi tačno 8 sati |

### Odjava

| Test | Proverava | Očekivano |
|---|---|---|
| `test_logout_revokes_token` | Token posle odjave | Odjava 204, isti token zatim dobija 401 `token_revoked` |
| `test_logout_requires_login` | Odjava bez tokena | 401 |

### Provera uloga (`role_required`)

| Test | Proverava | Očekivano |
|---|---|---|
| `test_role_required_without_token_is_401` | Bez tokena | 401 |
| `test_role_required_rejects_wrong_role` | Planinar na ruti za admina | 403, kod `forbidden` |
| `test_role_required_allows_matching_role` | Admin na ruti za admina | 200 |
| `test_deleted_user_token_is_rejected` | Token korisnika koji više ne postoji | 401, kod `user_not_found` |

## test_users.py: profil i slike

### Podaci profila

| Test | Proverava | Očekivano |
|---|---|---|
| `test_get_me_requires_login` | Bez tokena | 401 |
| `test_get_me_returns_profile` | Pregled profila | Svi podaci korisnika u camelCase obliku |
| `test_update_me_changes_data_but_not_role` | Izmena podataka, uz pokušaj slanja `role: ADMIN` | 200, podaci izmenjeni, uloga ostaje `HIKER` |
| `test_update_me_validates_fields` | Prazno obavezno polje | 422 sa greškom za to polje |
| `test_update_me_rejects_taken_email` | Tuđi email | 409 |
| `test_change_password_needs_correct_current_password` | Nova lozinka uz pogrešnu trenutnu | 422 za `currentPassword`, lozinka nije promenjena |
| `test_change_password` | Nova lozinka uz tačnu trenutnu | Prijava radi sa novom lozinkom |

### Slika profila

| Test | Proverava | Očekivano |
|---|---|---|
| `test_avatar_accepts_png_and_jpg` (2 slučaja) | PNG i JPG | 200, slika sačuvana sa ispravnim tipom, `avatarImageId` u odgovoru |
| `test_avatar_rejects_other_files` | Fajl sa imenom `.png` koji nije slika | 415 (tip se proverava po sadržaju, ne po imenu) |
| `test_avatar_rejects_more_than_5_mb` | Slika veća od 5 MB | 413 |
| `test_avatar_requires_file` | Zahtev bez fajla | 422, kod `image_missing` |

### Čitanje slike

| Test | Proverava | Očekivano |
|---|---|---|
| `test_image_is_public_and_returns_bytes` | `GET /api/images/<id>` bez tokena | 200, ispravan tip i sadržaj |
| `test_unknown_image_is_404` | Nepostojeća slika | 404 |

## test_role_requests.py: zahtev za ulogu autora

| Test | Proverava | Očekivano |
|---|---|---|
| `test_hiker_sends_request_and_admins_are_notified` | Planinar šalje zahtev | 201, status `PENDING`, adminima ide događaj uživo |
| `test_only_one_pending_request` | Drugi zahtev dok prvi čeka | 409, kod `request_pending` |
| `test_author_cannot_send_request` | Autor šalje zahtev | 403 |
| `test_my_latest_request` | `GET /api/role-requests/me` | Vraća poslednji zahtev korisnika |
| `test_only_admin_decides` | Autor pokušava da odobri | 403, uloga se ne menja |
| `test_approve_makes_author_and_sends_email` | Odobravanje | Status `APPROVED`, datum odluke, uloga `AUTHOR`, posao `send_email` sa imejlom korisnika |
| `test_reject_needs_reason` | Odbijanje bez razloga | 422 za `reason`, zahtev i dalje čeka, imejl ne ide |
| `test_reject_saves_reason_and_emails_it` | Odbijanje sa razlogom | Status `REJECTED`, razlog sačuvan i naveden u imejlu, uloga ostaje `HIKER` |
| `test_decided_request_cannot_be_decided_again` | Ponovna odluka | 409 |
| `test_unknown_request_is_404` | Nepostojeći zahtev | 404 |
| `test_send_email_job_uses_smtp` | Posao `send_email` u worker-u | Imejl ide preko SMTP-a sa ispravnim primaocem i naslovom |
| `test_without_mail_server_email_is_only_logged` | Bez `MAIL_SERVER` | Imejl se samo ispisuje, SMTP se ne poziva |

## test_admin.py: administracija

| Test | Proverava | Očekivano |
|---|---|---|
| `test_admin_routes_require_admin` | Planinar na admin rutama | 403 za sve |
| `test_list_users` | Lista korisnika | Svi korisnici, bez lozinke |
| `test_delete_user` | Brisanje korisnika | 204 |
| `test_deleted_user_token_stops_working` | Token obrisanog korisnika | 401 odmah posle brisanja |
| `test_admin_cannot_delete_self` | Admin briše sebe | 409, ništa nije obrisano |
| `test_delete_unknown_user_is_404` | Nepostojeći korisnik | 404 |
| `test_stats` | Brojači | Vraća statistiku |
| `test_role_requests_filter_by_status` | `?status=` | Podrazumevano `PENDING`, `all` vraća sve, nepoznat status 422 |

## test_trails.py: staze, keš lista i profil autora

| Test | Proverava | Očekivano |
|---|---|---|
| `test_trail_routes_require_login` | Rute staza i autora bez tokena | 401 |
| `test_list_passes_filters_and_returns_summaries` | `GET /api/trails` sa filterima | Filteri stižu do upita, `perPage` je ograničen na 50, lista ima kratak oblik staze |
| `test_list_rejects_bad_query` | Nepoznato sortiranje, težina, tip ili strana | 422 |
| `test_trail_details` | `GET /api/trails/<id>` | Deonice, koordinate, broj ocena i omiljenih, stanje korisnika (`me`) |
| `test_unknown_trail_is_404` | Nepostojeća staza | 404, kod `trail_not_found` |
| `test_only_author_creates_trail` | Planinar dodaje stazu | 403, ništa nije sačuvano |
| `test_author_creates_trail` | Autor dodaje stazu | 201, razmaci obrisani, deonice numerisane od 1, oznake sačuvane |
| `test_create_validates_fields` | Pogrešne koordinate, dužina, težina, deonice, naziv, grupa | 422 za to polje, ništa nije sačuvano |
| `test_other_author_cannot_change_trail` | Drugi autor menja ili briše tuđu stazu | 403, staza nepromenjena |
| `test_author_updates_own_trail_and_reports_moved_summit` | Izmena sa novim koordinatama | 200, podaci promenjeni, stare koordinate se prosleđuju radi brisanja keša prognoze |
| `test_update_without_moving_summit` | Izmena bez promene koordinata | Keš prognoze se ne dira |
| `test_author_deletes_own_trail` | Brisanje svoje staze | 204 |
| `test_trail_image_upload` | `PUT /api/trails/<id>/image` | Tuđa staza 403, pogrešan fajl 415, ispravna slika 200 |
| `test_list_is_computed_once_and_then_read_from_cache` | Keš liste | Drugi poziv čita iz Redis-a, TTL je postavljen |
| `test_cache_expires_after_ttl` | Istek keša | Posle TTL-a lista se računa ponovo |
| `test_invalidate_deletes_both_lists` | `invalidate_lists()` | Brišu se `cache:trails:popular` i `cache:authors:top` |
| `test_without_redis_list_is_computed_from_database` | Redis ne radi | Lista se računa iz baze, bez greške |
| `test_popular_route_uses_cache` | `GET /api/trails/popular` dva puta | Računa se samo jednom |
| `test_top_authors` | `GET /api/authors/top` i `top_authors(5)` | Najviše 10 autora; prvih 5 za PDF |
| `test_author_profile` | `GET /api/authors/<id>` | Statistika, najviši vrh, staze; bez imejla i adrese |
| `test_unknown_author_is_404` | Nepostojeći autor | 404, kod `author_not_found` |

## test_hikes.py: dnevnik prelazaka i rekord

| Test | Proverava | Očekivano |
|---|---|---|
| `test_hike_routes_require_login` | Sve rute prelazaka bez tokena | 401 |
| `test_create_hike` | Beleženje prelaska | 201, zapis pripada prijavljenom korisniku, u odgovoru nema imejla, pratioci se obaveštavaju |
| `test_hike_is_saved_even_if_notifying_fails` | Obaveštavanje pratilaca ne uspe | 201, prelazak je sačuvan |
| `test_create_hike_validates_fields` (6 slučajeva) | Budući ili prazan datum, trajanje 0 ili sa decimalama, negativna distanca, nepoznato vreme | 422 za to polje, ništa nije sačuvano |
| `test_create_hike_on_unknown_trail_is_404` | Prelazak na nepostojećoj stazi | 404, kod `trail_not_found` |
| `test_trail_hikes_and_record` | `GET /api/trails/<id>/hikes` | Svi prelasci su u listi; rekord je najbrži sa bar 95% dužine staze, brži ali kraći ne ulazi |
| `test_record_is_null_without_long_enough_hike` | Samo prekratki prelasci | `record: null` |
| `test_pick_record_prefers_earlier_hike_on_equal_time` | Dva jednaka trajanja | Rekord pripada ranijem prelasku |
| `test_trail_hikes_unknown_trail_is_404` | Lista za nepostojeću stazu | 404 |
| `test_my_hikes_returns_only_mine` | `GET /api/me/hikes` | Samo zapisi prijavljenog korisnika |
| `test_owner_updates_hike` | Vlasnik menja zapis | 200, podaci promenjeni, pratioci se ne obaveštavaju |
| `test_other_user_cannot_change_or_delete_hike` | Tuđi zapis | 403, kod `not_hike_owner`, zapis nepromenjen |
| `test_unknown_hike_is_404` | Izmena i brisanje nepostojećeg zapisa | 404 |
| `test_owner_deletes_hike` | Vlasnik briše zapis | 204 |
| `test_hike_image_upload` | `PUT /api/hikes/<id>/image` | Tuđi zapis 403, pogrešan fajl 415, ispravna slika 200 |

## test_interactions.py: ocene, omiljene, praćenje i komentari

| Test | Proverava | Očekivano |
|---|---|---|
| `test_interaction_routes_require_login` | Sve rute interakcija bez tokena | 401 |
| `test_rate_trail_and_change_rating` | Dve ocene, pa izmena jedne | Nov prosek, i dalje dve ocene; keširane liste se brišu posle svake |
| `test_author_cannot_rate_own_trail` | Autor ocenjuje svoju stazu | 403, kod `own_trail`, ništa nije sačuvano |
| `test_rating_must_be_whole_number_from_1_to_5` (5 slučajeva) | 0, 6, 4.5, tekst i prazna vrednost | 422 za `value` |
| `test_rate_unknown_trail_is_404` | Ocena nepostojeće staze | 404, kod `trail_not_found` |
| `test_add_and_remove_favorite` | Dodavanje dva puta, pa uklanjanje dva puta | Jedan zapis, zatim nijedan; tačan `favoriteCount`, keširane liste se brišu |
| `test_favorite_unknown_trail_is_404` | Omiljena nepostojeća staza | 404 |
| `test_my_favorites_returns_only_mine` | `GET /api/me/favorites` | Samo moje, poslednje dodata prva, sa prosekom ocena |
| `test_follow_and_unfollow` | Prati dva puta, pa prestani dva puta | Jedan zapis, zatim nijedan; ponavljanje nije greška |
| `test_follow_unknown_trail_is_404` | Praćenje nepostojeće staze | 404, kod `trail_not_found` |
| `test_list_comments_newest_first` | Lista komentara | Najnoviji prvi, bez imejla korisnika |
| `test_create_comment` | Nov komentar | 201, razmaci obrisani |
| `test_create_comment_validates_fields` (4 slučaja) | Prazan ili predugačak naslov i tekst | 422 za to polje, komentar i imejl ne nastaju |
| `test_comment_on_unknown_trail_is_404` | Komentar na nepostojećoj stazi | 404 |
| `test_comment_emails_trail_author` | Imejl autoru staze | Posao `send_email` sa imenom komentatora, nazivom staze, naslovom i tekstom |
| `test_author_commenting_own_trail_gets_no_email` | Autor komentariše svoju stazu | 201, bez imejla |
| `test_comment_is_saved_even_if_queue_fails` | Red poslova ne radi | 201, komentar je sačuvan |
| `test_comment_image_only_owner` | `PUT /api/comments/<id>/image` | Tuđi komentar 403, pogrešan fajl 415, ispravna slika 200 |
| `test_unknown_comment_image_is_404` | Slika za nepostojeći komentar | 404, kod `comment_not_found` |

## test_notifications.py: obaveštenja

| Test | Proverava | Očekivano |
|---|---|---|
| `test_notification_routes_require_login` | Rute bez tokena | 401 |
| `test_list_returns_only_mine_with_unread_count` | `GET /api/notifications` | Samo moja, najnovija prva, tačan `unreadCount` |
| `test_mark_as_read` | `PATCH .../read` dva puta | 200 oba puta, obaveštenje pročitano, broj nepročitanih manji |
| `test_other_users_notification_is_404` | Tuđe i nepostojeće obaveštenje | 404, kod `notification_not_found`, tuđe ostaje nepročitano |
| `test_new_hike_notifies_followers_but_not_the_hiker` | Nov prelazak na praćenoj stazi | Zapis i događaj `hike:new` svakom pratiocu, osim onome ko je zabeležio prelazak |
| `test_new_hike_without_followers_sends_nothing` | Jedini pratilac je zabeležio prelazak | Ništa se ne upisuje i ne šalje |
| `test_emit_failure_does_not_stop_other_followers` | Greška slanja jednom korisniku | Ostali dobijaju događaj, sva obaveštenja su upisana |

## test_reports.py: PDF izveštaj

| Test | Proverava | Očekivano |
|---|---|---|
| `test_report_routes_are_only_for_admin` | Bez tokena i kao autor | 401 i 403, posao ne nastaje |
| `test_request_only_queues_the_job` | `POST /api/admin/reports` | 202, stanje `PENDING`, posao `generate_report` u redu |
| `test_request_fails_when_queue_is_down` | Red poslova ne radi | 503, kod `service_unavailable`, izveštaj je `FAILED` |
| `test_report_status_and_unknown_report` | Stanje izveštaja i nepostojeći izveštaj | 200 sa stanjem; 404, kod `report_not_found` |
| `test_file_of_unfinished_report_is_409` (2 slučaja) | Preuzimanje za `PENDING` i `FAILED` | 409, kod `report_not_ready` |
| `test_download_ready_report` | Preuzimanje gotovog izveštaja | PDF kao prilog `izvestaj-<id>.pdf` |
| `test_job_creates_pdf_and_notifies_admin` | Posao u worker-u | Stanje `READY`, PDF u bazi, događaj `report:ready` adminu koji ga je tražio |
| `test_failed_job_marks_report_as_failed` | Greška pri čitanju podataka | Stanje `FAILED`, admin dobija događaj |
| `test_job_for_deleted_report_does_nothing` | Izveštaj je u međuvremenu obrisan | Posao se završava bez greške |
| `test_report_stays_ready_if_event_fails` | Slanje događaja ne uspe | Izveštaj ostaje `READY` |
| `test_pdf_without_any_data` | Nema ocena ni prelazaka | PDF se ipak pravi |
| `test_pdf_accepts_special_characters_in_names` | `<`, `>` i `&` u imenu i masivu | PDF se pravi bez greške |
| `test_font_has_all_serbian_letters` | Font uz projekat | Ima č, ć, đ, š, ž, i velika slova |

## Šta testovi ne pokrivaju

- Upite prema pravoj bazi: `find_followed_trails` i `create_notifications` proveravaju se ručno, posle `seed_demo.py` (vidi README, „Provera upozorenja uživo“).
- Upite prema pravoj bazi za korisnike i zahteve (`list_users`, `delete_user`, `user_image_ids`, `load_stats`...): proveravaju se ručno u admin panelu. Brisanje slika: posle brisanja korisnika `select count(*) from images;` treba da se smanji za broj njegovih slika (profil, staze, komentari, prelasci).
- Upite prema pravoj bazi za staze (`services/trails.py`: pretraga, statistika, popularne staze, top autori, profil autora, brisanje slika i keša prognoze): provereni ručno sa PostgreSQL-om i Redis-om posle `seed_demo.py`.
- Upite prema pravoj bazi za prelaske, praćenje i komentare (`api/hikes.py`, `api/interactions.py`, sa brisanjem slika): provereni ručno sa PostgreSQL-om i Redis-om posle `seed_demo.py`.
- Upite prema pravoj bazi za ocene, omiljene, obaveštenja i izveštaj (`favorite_trails`, `save_notifications`, `most_visited_massif`...), istovremene ocene istog korisnika i događaje `hike:new`, `storm:alert` i `report:ready` u pregledaču: provereni ručno posle `seed_demo.py`.
- Stvarno slanje imejla (ručno: Mailtrap) i događaj `role_request:new` uživo (ručno: admin panel otvoren u drugom pregledaču).
- Stvaran poziv Open-Meteo-a i stvarnu Socket.IO vezu (ručno: `listen_alerts.py`).
- Docker izgradnju i pokretanje svih servisa (ručno: `docker compose up -d --build`).
- Klijent (React): za sada nema automatskih testova.

## Dodavanje novih testova

1. Napravite `tests/test_<oblast>.py`; funkcije počinju sa `test_`.
2. Spoljne veze (baza, Redis, API) zamenite lažnim objektima, kao u postojećim fajlovima.
3. Posle dodavanja ažurirajte tabele iznad i ukupan broj.
