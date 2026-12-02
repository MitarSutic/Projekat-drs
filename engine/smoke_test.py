"""Proverava da ceo sistem radi zajedno: python smoke_test.py

Potrebno: kontejneri, Engine (python run.py), worker (python -m worker)
i klijent (npm.cmd run dev) moraju biti pokrenuti.
"""
import json
import time
import urllib.request

from app import create_app
from app.extensions import db, get_redis
from app.models import Role, User
from app.services.queue import enqueue
from worker.jobs.ping import result_key

ENGINE = "http://127.0.0.1:5000"
CLIENT = "http://localhost:5173"
results = []


def check(name):
    def wrap(fn):
        try:
            detail = fn()
            results.append((name, True, detail or ""))
        except Exception as error:  # prikazujemo uzrok umesto da se skripta prekine
            results.append((name, False, f"{type(error).__name__}: {error}"))
        return fn
    return wrap


def get(url, timeout=5):
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return response.status, response.read().decode()


@check("Engine: /api/health (baza i Redis)")
def _():
    status, body = get(f"{ENGINE}/api/health")
    data = json.loads(body)
    assert status == 200 and data["status"] == "ok", data
    return str(data["services"])


@check("Engine: jedinstven format greske")
def _():
    try:
        get(f"{ENGINE}/api/ne-postoji")
    except urllib.error.HTTPError as error:
        assert error.code == 404
        assert json.loads(error.read())["error"]["code"] == "not_found"
        return "404 sa poljem error.code"
    raise AssertionError("ocekivana greska 404")


@check("WebSocket: Socket.IO rukovanje")
def _():
    status, body = get(f"{ENGINE}/socket.io/?EIO=4&transport=polling")
    assert status == 200 and body.startswith("0{"), body[:60]
    return "veza moguca"


@check("Klijent: stranica se otvara")
def _():
    status, body = get(CLIENT)
    assert status == 200 and 'id="root"' in body
    return CLIENT


app = create_app()
with app.app_context():

    @check("Baza: 12 tabela i administrator")
    def _():
        tables = set(db.inspect(db.engine).get_table_names()) - {"alembic_version"}
        assert len(tables) == 12, sorted(tables)
        admin = db.session.scalar(db.select(User).filter_by(role=Role.ADMIN))
        assert admin, "nema administratora; pokrenite: python seed.py"
        return f"administrator {admin.email}"

    @check("Redis: upis i citanje")
    def _():
        redis = get_redis()
        redis.set("smoke:test", "ok", ex=10)
        assert redis.get("smoke:test") == "ok"
        return "radi"

    @check("Worker: posao prolazi kroz red")
    def _():
        job_id = enqueue("ping", {"message": "smoke"})
        for _ in range(50):
            raw = get_redis().get(result_key(job_id))
            if raw:
                return f"uradio proces {json.loads(raw)['pid']}"
            time.sleep(0.2)
        raise AssertionError("nema odgovora za 10 s; da li radi: python -m worker ?")

width = max(len(name) for name, _, _ in results)
for name, ok, detail in results:
    print(f"{'PROSLO ' if ok else 'PALO   '} {name.ljust(width)}  {detail}")
failed = sum(not ok for _, ok, _ in results)
print(f"\n{len(results) - failed} od {len(results)} provera je proslo.")
raise SystemExit(1 if failed else 0)
