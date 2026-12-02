"""Test podaci za razvoj i odbranu: korisnici, staze, ocene, pratioci, prelasci.

Pokretanje (posle `flask db upgrade` i seed.py):
    python seed_demo.py
U Docker-u:
    docker compose exec engine python seed_demo.py
Bezbedno je pokrenuti više puta; ako podaci već postoje, ništa se ne menja.
"""
import sys
from datetime import date

from app import create_app
from app.extensions import db
from app.models import (Comment, Difficulty, Favorite, Follow, Gender, HikeLog, Notification,
                        NotificationType, Rating, Role, Season, StartTime, Trail, TrailStep,
                        TrailType, User, WeatherCondition)

PASSWORD = "Demo1234!"
MARKER_EMAIL = "marko.autor@example.com"

USERS = [
    # ime, prezime, email, pol, uloga, rođenje
    ("Marko", "Petrović", MARKER_EMAIL, Gender.MALE, Role.AUTHOR, date(1988, 4, 12)),
    ("Jelena", "Jovanović", "jelena.autor@example.com", Gender.FEMALE, Role.AUTHOR, date(1991, 9, 3)),
    ("Ana", "Nikolić", "ana@example.com", Gender.FEMALE, Role.HIKER, date(1995, 2, 17)),
    ("Petar", "Ilić", "petar@example.com", Gender.MALE, Role.HIKER, date(1990, 11, 25)),
    ("Mila", "Stanković", "mila@example.com", Gender.FEMALE, Role.HIKER, date(2001, 6, 30)),
]

# autor, naziv, masiv, tip, km, uspon, najviša tačka, lat, lon, sezona, polazak, minuta,
# težina, grupa, oprema, oznake(markirana, voda, dom, deca, ljubimci), koraci
TRAILS = [
    (0, "Pančićev vrh sa Brzeća", "Kopaonik", TrailType.SUMMIT, 11.5, 780, 2017,
     43.2756, 20.8147, Season.ALL_YEAR, StartTime.MORNING, 300, Difficulty.MODERATE, 6,
     "Planinarske cipele, vetrovka, 2 l vode.", (True, True, True, False, True),
     ["Brzeće do Gobelje reke, blag uspon kroz šumu.", "Uspon kroz smrčevu šumu do Karaman grebena.",
      "Greben do Pančićevog vrha, otvoren pogled."]),
    (0, "Midžor sa Dojkinaca", "Stara planina", TrailType.SUMMIT, 19.0, 1150, 2169,
     43.3922, 22.5819, Season.SUMMER, StartTime.EARLY_MORNING, 480, Difficulty.DEMANDING, 5,
     "Čvrste cipele, štapovi, zaštita od sunca, hrana za ceo dan.", (True, True, True, False, False),
     ["Dojkinci, put uz Dojkinačku reku.", "Strmi uspon do Babin zub grebena.",
      "Greben do Midžora, najviše tačke Srbije."]),
    (1, "Tornik kružna staza", "Zlatibor", TrailType.LOOP, 7.2, 280, 1496,
     43.6747, 19.6903, Season.ALL_YEAR, StartTime.MORNING, 150, Difficulty.EASY, 10,
     "Udobna obuća, voda.", (True, True, True, True, True),
     ["Start kod Gold gondole.", "Kružna staza kroz borovu šumu.", "Povratak preko vidikovca."]),
    (1, "Crveni čot grebenom", "Fruška gora", TrailType.RIDGE, 13.8, 420, 539,
     45.1544, 19.7075, Season.AUTUMN, StartTime.MIDDAY, 240, Difficulty.EASY, 12,
     "Lagana obuća, kabanica.", (True, False, True, True, True),
     ["Iriški venac, početak staze.", "Grebenom kroz hrastove šume.", "Spust do Crvenog čota."]),
    (0, "Šiljak sa Rtnja", "Rtanj", TrailType.SUMMIT, 8.4, 760, 1565,
     43.7769, 21.9094, Season.SPRING, StartTime.MORNING, 240, Difficulty.MODERATE, 4,
     "Čvrste cipele, rukavice za prolaze preko kamena.", (True, False, True, False, True),
     ["Selo Rtanj, put ka planinarskom domu.", "Strm kameni uspon.", "Vrh Šiljak."]),
    (1, "Jankov kamen", "Golija", TrailType.ONE_WAY, 9.6, 520, 1833,
     43.3078, 20.2750, Season.SUMMER, StartTime.MORNING, 270, Difficulty.MODERATE, 8,
     "Planinarske cipele, vetrovka.", (False, True, True, False, False),
     ["Studenica, put prema Goliji.", "Šumski put do visoravni.", "Jankov kamen i vidikovac."]),
]

# korisnik (indeks u USERS), staza (indeks u TRAILS), ocena
RATINGS = [(2, 0, 5), (3, 0, 4), (4, 0, 5), (2, 1, 4), (3, 1, 5), (2, 2, 4), (4, 2, 5),
           (3, 3, 3), (4, 3, 4), (2, 4, 5), (3, 5, 4)]
FAVORITES = [(2, 0), (2, 4), (3, 1), (4, 2), (4, 0)]
FOLLOWS = [(2, 0), (2, 1), (3, 0), (3, 4), (4, 2), (4, 3), (2, 5)]
COMMENTS = [
    (2, 0, "Odlična tura", "Lep uspon, vidik sa vrha je nagrada. Preporuka za jesen."),
    (3, 0, "Vetrovito na vrhu", "Ponesite dodatni sloj odeće, na grebenu je jak vetar."),
    (4, 2, "Idealno za porodicu", "Lak uspon, deca su prešla bez problema."),
    (3, 1, "Zahtevno ali vredi", "Krenuli u 5 ujutru, vrh smo osvojili oko podneva."),
]
# korisnik, staza, datum, minuta, km, vreme
HIKES = [
    (2, 0, date(2026, 10, 4), 290, 11.5, WeatherCondition.SUNNY),
    (3, 0, date(2026, 10, 11), 320, 11.8, WeatherCondition.CLOUDY),
    (4, 0, date(2026, 9, 20), 275, 11.4, WeatherCondition.SUNNY),
    (3, 1, date(2026, 8, 15), 500, 19.3, WeatherCondition.FOG),
    (2, 2, date(2026, 11, 1), 140, 7.2, WeatherCondition.SUNNY),
    (4, 2, date(2026, 11, 8), 155, 7.3, WeatherCondition.RAIN),
    (3, 4, date(2026, 5, 17), 230, 8.5, WeatherCondition.SUNNY),
    (2, 4, date(2026, 5, 24), 245, 8.4, WeatherCondition.CLOUDY),
]


def seed_demo() -> None:
    if db.session.scalar(db.select(User).filter_by(email=MARKER_EMAIL)):
        print("Test podaci već postoje, ništa nije promenjeno.")
        return

    users = []
    for first, last, email, gender, role, born in USERS:
        user = User(first_name=first, last_name=last, email=email, birth_date=born,
                    gender=gender, country="Srbija", street="Knez Mihailova",
                    street_number="1", role=role)
        user.set_password(PASSWORD)
        users.append(user)
    db.session.add_all(users)
    db.session.flush()

    trails = []
    for (author, name, massif, kind, km, ascent, top, lat, lon, season, start, minutes,
         difficulty, group, equipment, flags, steps) in TRAILS:
        marked, water, lodge, kids, pets = flags
        trails.append(Trail(
            author_id=users[author].id, name=name, massif=massif, trail_type=kind,
            length_km=km, ascent_m=ascent, highest_point_m=top, summit_lat=lat, summit_lon=lon,
            season=season, start_time=start, duration_minutes=minutes, difficulty=difficulty,
            group_size=group, equipment=equipment, is_marked=marked, has_water=water,
            has_lodge=lodge, kid_friendly=kids, pets_allowed=pets,
            steps=[TrailStep(position=i, description=text) for i, text in enumerate(steps, 1)],
        ))
    db.session.add_all(trails)
    db.session.flush()

    for u, t, value in RATINGS:
        db.session.add(Rating(user_id=users[u].id, trail_id=trails[t].id, value=value))
    for u, t in FAVORITES:
        db.session.add(Favorite(user_id=users[u].id, trail_id=trails[t].id))
    for u, t in FOLLOWS:
        db.session.add(Follow(user_id=users[u].id, trail_id=trails[t].id))
    for u, t, title, text in COMMENTS:
        db.session.add(Comment(user_id=users[u].id, trail_id=trails[t].id, title=title, text=text))
    for u, t, day, minutes, km, weather in HIKES:
        db.session.add(HikeLog(user_id=users[u].id, trail_id=trails[t].id, hiked_on=day,
                               duration_minutes=minutes, distance_km=km, weather=weather))
    db.session.add(Notification(
        user_id=users[2].id, trail_id=trails[0].id, type=NotificationType.NEW_HIKE,
        message=f"{users[3].first_name} {users[3].last_name} je prešao stazu „{trails[0].name}“."))

    db.session.commit()
    print(f"Napravljeno: {len(users)} korisnika, {len(trails)} staza, {len(RATINGS)} ocena, "
          f"{len(FOLLOWS)} praćenja, {len(HIKES)} prelazaka.")
    print(f"Lozinka za sve test naloge: {PASSWORD}")
    for first, last, email, *_ in USERS:
        print(f"  {email}")


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        try:
            seed_demo()
        except Exception:
            db.session.rollback()
            print("Upis test podataka nije uspeo.", file=sys.stderr)
            raise
