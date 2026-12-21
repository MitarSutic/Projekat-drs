"""PDF izveštaji (samo administrator).

Zahtev samo dodaje posao u red i odmah vraća 202. PDF pravi worker (services/reports.py), a
kad je gotov, admin dobija događaj `report:ready` i preuzima fajl.
"""
import logging
from io import BytesIO

from flask import Blueprint, jsonify, send_file

from ..errors import ApiError
from ..extensions import db
from ..models import Report, ReportStatus, Role
from ..services.auth import current_user, role_required
from ..services.queue import enqueue
from ..services.reports import report_json

bp = Blueprint("reports", __name__, url_prefix="/admin/reports")
log = logging.getLogger(__name__)


# ---------- rad sa bazom (u testovima se zamenjuje) ----------

def save_report(report: Report) -> None:
    db.session.add(report)
    db.session.commit()


def load_report(report_id: int) -> Report | None:
    return db.session.get(Report, report_id)


# ---------- pomoćne ----------

def report_or_404(report_id: int) -> Report:
    report = load_report(report_id)
    if report is None:
        raise ApiError(404, "report_not_found", "Izveštaj ne postoji.")
    return report


# ---------- rute ----------

@bp.post("")
@role_required(Role.ADMIN)
def request_report():
    report = Report(requested_by=current_user().id, status=ReportStatus.PENDING)
    save_report(report)
    try:
        enqueue("generate_report", {"reportId": report.id})
    except Exception:
        log.exception("Izveštaj %s nije dodat u red", report.id)
        report.status = ReportStatus.FAILED
        save_report(report)
        raise ApiError(503, "service_unavailable", "Izveštaj trenutno ne može da se napravi. Pokušajte kasnije.")
    return jsonify(report=report_json(report)), 202


@bp.get("/<int:report_id>")
@role_required(Role.ADMIN)
def get_report(report_id: int):
    return jsonify(report=report_json(report_or_404(report_id)))


@bp.get("/<int:report_id>/file")
@role_required(Role.ADMIN)
def download_report(report_id: int):
    report = report_or_404(report_id)
    if report.status != ReportStatus.READY:
        raise ApiError(409, "report_not_ready", "Izveštaj još nije spreman.")
    return send_file(
        BytesIO(report.content),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"izvestaj-{report.id}.pdf",
    )
