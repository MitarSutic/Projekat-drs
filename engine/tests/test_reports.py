"""PDF izveštaj: rute za admina, posao u worker-u i sam PDF (baza, red i Socket.IO su zamenjeni)."""
import itertools
from datetime import date

import pytest
from flask_jwt_extended import create_access_token
from reportlab.pdfbase.ttfonts import TTFont

from app import create_app
from app.api import reports as reports_api
from app.models import Report, ReportStatus, Role
from app.services import auth as auth_service
from app.services import reports as report_service
from worker.jobs import HANDLERS

from .test_auth import FakeUsers, make_user
from .test_health import TEST_CONFIG

DATA = {
    "authors": [
        {"id": 1, "firstName": "Đorđe", "lastName": "Šćepanović", "ratingAvg": 4.67, "ratingCount": 3, "trailCount": 2},
    ],
    "massif": {"name": "Stara planina", "hikes": 5},
    "totalHikes": 8,
}


class World:
    """Korisnici, izveštaji, red poslova i događaji u memoriji."""

    def __init__(self):
        self.users = FakeUsers()
        self.reports = {}
        self.jobs = []       # poslovi dodati u red
        self.emitted = []    # (događaj, podaci, soba)
        self.ids = itertools.count(1)

    def save_report(self, report):
        if report.id is None:
            report.id = next(self.ids)
        self.reports[report.id] = report

    def add_report(self, status=ReportStatus.PENDING, content=None):
        report = Report(requested_by=1, status=status, content=content)
        self.save_report(report)
        return report

    def finish(self, report, status, content=None):
        report.status, report.content = status, content


@pytest.fixture
def app():
    return create_app(TEST_CONFIG)


@pytest.fixture
def world(monkeypatch):
    w = World()
    monkeypatch.setattr(auth_service, "load_user", w.users.by_id.get)
    monkeypatch.setattr(reports_api, "save_report", w.save_report)
    monkeypatch.setattr(reports_api, "load_report", w.reports.get)
    monkeypatch.setattr(reports_api, "enqueue", lambda job_type, payload: w.jobs.append((job_type, payload)))
    monkeypatch.setattr(report_service, "load_report", w.reports.get)
    monkeypatch.setattr(report_service, "finish", w.finish)
    monkeypatch.setattr(report_service, "rollback", lambda: None)
    monkeypatch.setattr(report_service, "report_data", lambda: DATA)
    monkeypatch.setattr(
        report_service.socketio, "emit",
        lambda event, payload, to=None: w.emitted.append((event, payload, to)),
    )
    w.users.add(make_user(user_id=1, role=Role.ADMIN, email="admin@example.com"))
    w.users.add(make_user(user_id=2, role=Role.AUTHOR, email="marko@example.com"))
    return w


@pytest.fixture
def headers(app, world):
    with app.app_context():
        return {
            name: {"Authorization": f"Bearer {create_access_token(identity=str(user_id))}"}
            for name, user_id in {"admin": 1, "author": 2}.items()
        }


@pytest.fixture
def client(app, world):
    return app.test_client()


# ---------- rute ----------

def test_report_routes_are_only_for_admin(client, world, headers):
    report = world.add_report(ReportStatus.READY, b"%PDF")
    requests = [
        ("post", "/api/admin/reports"),
        ("get", f"/api/admin/reports/{report.id}"),
        ("get", f"/api/admin/reports/{report.id}/file"),
    ]
    for method, url in requests:
        assert getattr(client, method)(url).status_code == 401, url
        assert getattr(client, method)(url, headers=headers["author"]).status_code == 403, url
    assert world.jobs == []


def test_request_only_queues_the_job(client, world, headers):
    response = client.post("/api/admin/reports", headers=headers["admin"])

    body = response.get_json()["report"]
    assert response.status_code == 202
    assert body["status"] == "PENDING"
    assert world.jobs == [("generate_report", {"reportId": body["id"]})]
    assert world.reports[body["id"]].requested_by == 1


def test_request_fails_when_queue_is_down(client, world, headers, monkeypatch):
    def broken_enqueue(job_type, payload):
        raise ConnectionError("Redis ne radi")

    monkeypatch.setattr(reports_api, "enqueue", broken_enqueue)

    response = client.post("/api/admin/reports", headers=headers["admin"])

    assert response.status_code == 503
    assert response.get_json()["error"]["code"] == "service_unavailable"
    assert [r.status for r in world.reports.values()] == [ReportStatus.FAILED]


def test_report_status_and_unknown_report(client, world, headers):
    report = world.add_report()

    body = client.get(f"/api/admin/reports/{report.id}", headers=headers["admin"]).get_json()

    assert body["report"]["id"] == report.id and body["report"]["status"] == "PENDING"
    for url in ("/api/admin/reports/99", "/api/admin/reports/99/file"):
        response = client.get(url, headers=headers["admin"])
        assert response.status_code == 404
        assert response.get_json()["error"]["code"] == "report_not_found"


@pytest.mark.parametrize("status", [ReportStatus.PENDING, ReportStatus.FAILED])
def test_file_of_unfinished_report_is_409(client, world, headers, status):
    report = world.add_report(status)

    response = client.get(f"/api/admin/reports/{report.id}/file", headers=headers["admin"])

    assert response.status_code == 409
    assert response.get_json()["error"]["code"] == "report_not_ready"


def test_download_ready_report(client, world, headers):
    report = world.add_report(ReportStatus.READY, b"%PDF-sadrzaj")

    response = client.get(f"/api/admin/reports/{report.id}/file", headers=headers["admin"])

    assert response.status_code == 200
    assert response.mimetype == "application/pdf" and response.data == b"%PDF-sadrzaj"
    assert "attachment" in response.headers["Content-Disposition"]
    assert f"izvestaj-{report.id}.pdf" in response.headers["Content-Disposition"]


# ---------- posao u worker-u ----------

def test_job_creates_pdf_and_notifies_admin(world):
    report = world.add_report()

    HANDLERS["generate_report"]("job1", {"reportId": report.id})

    assert report.status == ReportStatus.READY and report.content.startswith(b"%PDF")
    event, payload, room = world.emitted[0]
    assert (event, room) == ("report:ready", "user:1")
    assert payload["id"] == report.id and payload["status"] == "READY"


def test_failed_job_marks_report_as_failed(world, monkeypatch):
    def broken_data():
        raise RuntimeError("baza ne radi")

    monkeypatch.setattr(report_service, "report_data", broken_data)
    report = world.add_report()

    HANDLERS["generate_report"]("job1", {"reportId": report.id})

    assert report.status == ReportStatus.FAILED and report.content is None
    assert world.emitted[0][1]["status"] == "FAILED"


def test_job_for_deleted_report_does_nothing(world):
    HANDLERS["generate_report"]("job1", {"reportId": 99})

    assert world.emitted == []


def test_report_stays_ready_if_event_fails(world, monkeypatch):
    def broken_emit(event, payload, to=None):
        raise ConnectionError("Redis ne radi")

    monkeypatch.setattr(report_service.socketio, "emit", broken_emit)
    report = world.add_report()

    HANDLERS["generate_report"]("job1", {"reportId": report.id})

    assert report.status == ReportStatus.READY


# ---------- PDF ----------

def test_pdf_without_any_data():
    pdf = report_service.render_pdf({"authors": [], "massif": None, "totalHikes": 0}, date(2026, 12, 20))

    assert pdf.startswith(b"%PDF")


def test_pdf_accepts_special_characters_in_names():
    author = {**DATA["authors"][0], "firstName": "<b>Ana", "lastName": "Nikolić & sin"}
    data = {**DATA, "authors": [author], "massif": {"name": "Tara <1500 m", "hikes": 1}}

    assert report_service.render_pdf(data).startswith(b"%PDF")


def test_font_has_all_serbian_letters():
    glyphs = TTFont("provera", str(report_service.FONT_PATH)).face.charToGlyph

    assert [letter for letter in "čćđšžČĆĐŠŽ" if ord(letter) not in glyphs] == []
