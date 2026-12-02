"""Šalje probni posao i čeka rezultat: python -m worker.send_test"""
import json
import sys
import time

from app import create_app
from app.extensions import get_redis
from app.services.queue import enqueue

from .jobs.ping import result_key


def main() -> None:
    app = create_app()
    with app.app_context():
        job_id = enqueue("ping", {"message": "zdravo"})
        print(f"Posao {job_id[:8]} je dodat u red, čekam worker...")
        for _ in range(50):
            raw = get_redis().get(result_key(job_id))
            if raw:
                result = json.loads(raw)
                print(f"Uradio ga je proces {result['pid']}, poruka: {result['message']}")
                return
            time.sleep(0.2)
    sys.exit("Nema odgovora posle 10 s. Da li je pokrenut: python -m worker ?")


if __name__ == "__main__":
    main()
