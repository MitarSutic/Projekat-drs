"""Provere reda poslova bez pokrenutog Redis-a."""
import json

import pytest

from app import create_app
from app.services.queue import QUEUE_KEY, enqueue
from worker.jobs import ping
from worker.runner import execute

from .test_health import TEST_CONFIG


class FakeRedis:
    def __init__(self):
        self.lists, self.values = {}, {}

    def lpush(self, key, value):
        self.lists.setdefault(key, []).insert(0, value)

    def set(self, key, value, ex=None):
        self.values[key] = value


@pytest.fixture
def fake_redis():
    app = create_app(TEST_CONFIG)
    app.extensions["redis"] = FakeRedis()
    with app.app_context():
        yield app.extensions["redis"]


def test_enqueue_adds_job_to_queue(fake_redis):
    job_id = enqueue("ping", {"message": "test"})

    job = json.loads(fake_redis.lists[QUEUE_KEY][0])
    assert job == {"id": job_id, "type": "ping", "payload": {"message": "test"}}


def test_ping_job_saves_result(fake_redis, monkeypatch):
    monkeypatch.setattr(ping.time, "sleep", lambda seconds: None)

    execute({"id": "abc", "type": "ping", "payload": {"message": "test"}})

    assert json.loads(fake_redis.values[ping.result_key("abc")])["message"] == "test"


def test_unknown_job_type_is_rejected(fake_redis):
    with pytest.raises(ValueError):
        execute({"id": "abc", "type": "nepostojeci"})
