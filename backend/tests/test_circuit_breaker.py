"""Devre kesici: kapalı -> açık -> yarı açık; Redis ile kopyalar arası paylaşım, süreç içi yedek, metrikler.

openFDA istemcisiyle birlikte davranışı: tests/test_openfda.py.
"""

import pytest

from app.config import get_settings
from app.services import circuit_breaker as cb
from tests.fake_redis import BrokenRedis, FakeRedis


class Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


def breaker(redis=None, use_redis=False, **kw):
    clock = Clock()
    b = cb.CircuitBreaker("test", failure_threshold=3, window_seconds=60, recovery_seconds=30, redis=redis,
                          use_redis=use_redis, clock=clock, **kw)
    return b, clock


def _fail(b):
    with pytest.raises(RuntimeError), b.guard():
        raise RuntimeError("bağımlılık çöktü")


# ---------------- Devre kesici ----------------
@pytest.mark.parametrize("backend", ["local", "redis"])
def test_breaker_opens_half_opens_and_closes(backend):
    fake = FakeRedis() if backend == "redis" else None
    b, clock = breaker(redis=fake, use_redis=fake is not None)
    for _ in range(2):
        _fail(b)
    assert b.state == cb.CLOSED
    _fail(b)
    assert b.state == cb.OPEN
    with pytest.raises(cb.CircuitOpenError):  # açıkken çağrı yapılmaz
        b.call(lambda: pytest.fail("çağrılmamalıydı"))
    clock.t += 31
    assert b.state == cb.HALF_OPEN
    assert b.allow() is True and b.allow() is False  # yarı açık: tek deneme
    b.record_success()
    assert b.state == cb.CLOSED and b.call(lambda: 42) == 42
    if fake is not None:
        assert fake.hashes == {} or fake.hget("cb:test:state", "state") in (None, cb.CLOSED)


@pytest.mark.parametrize("backend", ["local", "redis"])
def test_breaker_failed_probe_reopens(backend):
    fake = FakeRedis() if backend == "redis" else None
    b, clock = breaker(redis=fake, use_redis=fake is not None)
    for _ in range(3):
        _fail(b)
    clock.t += 31
    _fail(b)  # deneme çağrısı başarısız
    assert b.state == cb.OPEN
    clock.t += 10
    assert b.allow() is False


def test_breaker_window_slides_and_ignored_errors_do_not_count():
    b, clock = breaker(ignore=(KeyError,))
    _fail(b)
    _fail(b)
    clock.t += 61  # eski hatalar pencereden düştü
    _fail(b)
    assert b.state == cb.CLOSED
    for _ in range(5):
        with pytest.raises(KeyError), b.guard():
            raise KeyError("bulunamadı")
    assert b.state == cb.CLOSED


def test_breaker_state_shared_between_replicas_via_redis():
    fake = FakeRedis()
    a, clock = breaker(redis=fake, use_redis=True)
    other = cb.CircuitBreaker("test", failure_threshold=3, window_seconds=60, recovery_seconds=30, redis=fake,
                              clock=clock)
    for _ in range(3):
        _fail(a)
    assert other.state == cb.OPEN and other.allow() is False
    clock.t += 31
    assert other.allow() is True and a.allow() is False  # tek deneme tüm kopyalarda tek


def test_breaker_falls_back_to_local_when_redis_broken():
    b, _ = breaker(redis=BrokenRedis(), use_redis=True)
    for _ in range(3):
        _fail(b)
    assert b.state == cb.OPEN


def test_breaker_metrics_exported():
    from prometheus_client import generate_latest

    b, _ = breaker()
    for _ in range(3):
        _fail(b)
    out = generate_latest().decode()
    assert 'circuit_breaker_state{name="test"} 2.0' in out
    assert 'circuit_breaker_opened_total{name="test"}' in out


def test_disabled_breaker_always_allows(monkeypatch):
    monkeypatch.setattr(get_settings(), "circuit_breaker_enabled", False)
    cb.reset_breakers()
    b = cb.get_breaker("kapali")
    for _ in range(10):
        _fail(b)
    assert b.allow() and b.state == cb.CLOSED
