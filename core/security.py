"""Password sign-in, signed cookies and rate limits."""
import hashlib
import hmac
import time
from collections import defaultdict, deque

from core import config

SESSION_SECONDS = 7 * 24 * 3600


def _sign(value: str) -> str:
    # The key depends on the password, so changing the password signs everyone out.
    key = hashlib.sha256(b"paxa-session:" + config.PASSWORD.encode()).digest()
    return hmac.new(key, value.encode(), hashlib.sha256).hexdigest()


def password_ok(attempt: str) -> bool:
    if not config.OWNER_ENABLED:
        return False
    digest = lambda text: hashlib.sha256(text.encode()).digest()
    return hmac.compare_digest(digest(attempt), digest(config.PASSWORD))


def new_owner_cookie() -> str:
    expires = str(int(time.time()) + SESSION_SECONDS)
    return f"{expires}.{_sign(expires)}"


def owner_cookie_ok(cookie: str | None) -> bool:
    if not config.OWNER_ENABLED or not cookie:
        return False
    expires, _, signature = cookie.partition(".")
    if not expires.isascii() or not expires.isdigit():
        return False
    if not hmac.compare_digest(signature.encode(), _sign(expires).encode()):
        return False
    return int(expires) > time.time()


class RateLimit:
    def __init__(self, limit: int, seconds: int):
        self.limit, self.seconds = limit, seconds
        self._hits: dict[str, deque] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        cutoff = time.monotonic() - self.seconds
        if len(self._hits) > 5000:
            self._hits = defaultdict(deque, {k: v for k, v in self._hits.items() if v and v[-1] > cutoff})
        hits = self._hits[key]
        while hits and hits[0] <= cutoff:
            hits.popleft()
        if len(hits) >= self.limit:
            return False
        hits.append(time.monotonic())
        return True
