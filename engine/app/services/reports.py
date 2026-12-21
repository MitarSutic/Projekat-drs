"""PDF izveštaj za administratora: 5 najboljih autora, najposećeniji masiv i ukupan broj prelazaka.

Ruta (api/reports.py) samo upisuje zahtev i dodaje posao u red. PDF pravi worker
(worker/jobs/generate_report.py), koji poziva `generate` i na kraju javlja adminu da je gotov.
"""
import logging
from datetime import date
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle

from ..extensions import db, socketio
from ..models import HikeLog, Report, ReportStatus, Trail
from ..sockets import user_room
from .trails import top_authors

log = logging.getLogger(__name__)

REPORT_READY_EVENT = "report:ready"
TOP_AUTHORS_IN_REPORT = 5

# Ugrađeni PDF fontovi nemaju č, ć, đ; ovaj ide uz projekat, pa je isti na Windows-u i u Docker-u.
FONT_NAME = "DejaVuSans"
FONT_PATH = Path(__file__).resolve().parents[1] / "assets" / "fonts" / "DejaVuSans.ttf"

GREEN = colors.HexColor("#1f4d36")
LIGHT = colors.HexColor("#e3ece6")


def report_json(report: Report) -> dict:
    return {
        "id": report.id,
        "status": report.status.value,
        "createdAt": report.created_at.isoformat() if report.created_at else None,
    }


# ---------- rad sa bazom (u testovima se zamenjuje) ----------

def load_report(report_id: int) -> Report | None:
    return db.session.get(Report, report_id)


def most_visited_massif() -> dict | None:
    """Masiv sa najviše zabeleženih prelazaka ili None ako ih nema."""
    hikes = db.func.count(HikeLog.id)
    row = db.session.execute(
        db.select(Trail.massif, hikes)
        .join(HikeLog, HikeLog.trail_id == Trail.id)
        .group_by(Trail.massif)
        .order_by(hikes.desc(), Trail.massif.asc())
        .limit(1)
    ).first()
    return {"name": row[0], "hikes": int(row[1])} if row else None


def count_hikes() -> int:
    return db.session.scalar(db.select(db.func.count()).select_from(HikeLog))


def finish(report: Report, status: ReportStatus, content: bytes | None = None) -> None:
    report.status = status
    report.content = content
    db.session.commit()


def rollback() -> None:
    db.session.rollback()


# ---------- sadržaj i PDF ----------

def report_data() -> dict:
    return {
        "authors": top_authors(TOP_AUTHORS_IN_REPORT),
        "massif": most_visited_massif(),
        "totalHikes": count_hikes(),
    }


def _authors_table(authors: list[dict], text: ParagraphStyle) -> Table:
    head = ParagraphStyle("head", parent=text, textColor=colors.white)
    rows = [[Paragraph(title, head) for title in ("#", "Autor", "Prosečna ocena", "Broj ocena", "Broj staza")]]
    for place, author in enumerate(authors, start=1):
        # ime unosi korisnik, a Paragraph čita XML oznake, pa se znakovi < i & menjaju
        name = escape(f"{author['firstName']} {author['lastName']}")
        average = f"{author['ratingAvg']:.2f}".replace(".", ",")
        cells = (str(place), name, average, str(author["ratingCount"]), str(author["trailCount"]))
        rows.append([Paragraph(cell, text) for cell in cells])
    table = Table(rows, colWidths=[1 * cm, 6.2 * cm, 3.5 * cm, 2.9 * cm, 2.9 * cm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), GREEN),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#b9c6bd")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return table


def render_pdf(data: dict, created: date | None = None) -> bytes:
    """Pravi PDF od podataka iz `report_data`. Ne čita bazu."""
    if FONT_NAME not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(FONT_NAME, str(FONT_PATH)))
    day = created or date.today()

    text = ParagraphStyle("text", fontName=FONT_NAME, fontSize=10.5, leading=15)
    title = ParagraphStyle("title", parent=text, fontSize=20, leading=26, textColor=GREEN)
    heading = ParagraphStyle(
        "heading", parent=text, fontSize=13.5, leading=18, textColor=GREEN, spaceBefore=18, spaceAfter=6
    )

    if data["authors"]:
        authors = _authors_table(data["authors"], text)
    else:
        authors = Paragraph("Još nema ocenjenih staza, pa nema ni najboljih autora.", text)
    massif = data["massif"]
    if massif:
        visited = f"{escape(massif['name'])} (broj zabeleženih prelazaka: {massif['hikes']})"
    else:
        visited = "Još nema zabeleženih prelazaka."

    story = [
        Paragraph("Planinarske staze: izveštaj", title),
        Paragraph(f"Datum: {day.day}. {day.month}. {day.year}.", text),
        Paragraph("Autori sa najboljom prosečnom ocenom staza", heading),
        authors,
        Paragraph("Najposećeniji planinski masiv", heading),
        Paragraph(visited, text),
        Paragraph("Ukupan broj prelazaka u sistemu", heading),
        Paragraph(str(data["totalHikes"]), text),
    ]
    output = BytesIO()
    SimpleDocTemplate(
        output, pagesize=A4, title="Planinarske staze: izveštaj", author="Planinarske staze",
        leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
    ).build(story)
    return output.getvalue()


# ---------- posao u worker-u ----------

def notify_ready(report: Report) -> None:
    """Admin koji je tražio izveštaj dobija događaj uživo; klijent stanje proverava i sam."""
    try:
        socketio.emit(REPORT_READY_EVENT, report_json(report), to=user_room(report.requested_by))
    except Exception:
        log.exception("Slanje uživo za izveštaj %s nije uspelo", report.id)


def generate(report_id: int) -> None:
    """Pravi PDF i upisuje ga u bazu. Ako ne uspe, izveštaj dobija stanje FAILED."""
    report = load_report(report_id)
    if report is None:
        log.warning("Izveštaj %s ne postoji (admin je možda obrisan)", report_id)
        return
    try:
        content = render_pdf(report_data())
    except Exception:
        log.exception("Izveštaj %s nije napravljen", report_id)
        rollback()
        finish(report, ReportStatus.FAILED)
    else:
        finish(report, ReportStatus.READY, content)
    notify_ready(report)
