"""Circuit breaker za spoljni servis. Stanje je u Redis-u, pa ga dele Engine i worker.

Zatvoren:  pozivi prolaze, greške se broje (prozor 5 min).
Otvoren:   5 grešaka zaredom -> 60 s nema poziva uopšte.
Poluotvoren: posle 60 s samo JEDAN probni poziv (cb:probe, SET NX); uspeh zatvara,
           neuspeh ponovo otvara na 60 s.
"""

FAILURES_KEY = "cb:failures"
OPEN_KEY = "cb:open"
TRIPPED_KEY = "cb:tripped"
PROBE_KEY = "cb:probe"

FAILURE_THRESHOLD = 5
FAILURE_WINDOW = 300
OPEN_SECONDS = 60
TRIPPED_SECONDS = 3600
PROBE_SECONDS = 10


class CircuitBreaker:
    def __init__(self, redis):
        self.redis = redis

    def allow(self) -> bool:
        """Da li sme da se pozove spoljni servis."""
        if self.redis.exists(OPEN_KEY):
            return False
        if self.redis.exists(TRIPPED_KEY):
            # poluotvoreno: samo jedan proces dobija probu
            return bool(self.redis.set(PROBE_KEY, "1", nx=True, ex=PROBE_SECONDS))
        return True

    def success(self) -> None:
        self.redis.delete(FAILURES_KEY, OPEN_KEY, TRIPPED_KEY, PROBE_KEY)

    def failure(self) -> None:
        half_open = bool(self.redis.exists(TRIPPED_KEY))
        count = self.redis.incr(FAILURES_KEY)
        self.redis.expire(FAILURES_KEY, FAILURE_WINDOW)
        if half_open or count >= FAILURE_THRESHOLD:
            self.redis.set(OPEN_KEY, "1", ex=OPEN_SECONDS)
            self.redis.set(TRIPPED_KEY, "1", ex=TRIPPED_SECONDS)
            self.redis.delete(FAILURES_KEY, PROBE_KEY)

    def state(self) -> str:
        if self.redis.exists(OPEN_KEY):
            return "open"
        if self.redis.exists(TRIPPED_KEY):
            return "half-open"
        return "closed"
