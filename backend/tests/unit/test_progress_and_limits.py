from datetime import date, timedelta

import pytest

from app.core.rate_limit import RateLimiter
from app.services.progress import compute_streaks

D = date(2026, 5, 10)


@pytest.mark.parametrize(
    ("days", "current", "longest"),
    [
        ([], 0, 0),
        ([D], 1, 1),
        ([D - timedelta(days=1)], 1, 1),  # yesterday still counts as an active streak
        ([D - timedelta(days=2)], 0, 1),  # gap: streak broken
        ([D, D - timedelta(days=1), D - timedelta(days=2)], 3, 3),
        ([D, D - timedelta(days=1), D - timedelta(days=5), D - timedelta(days=6), D - timedelta(days=7)], 2, 3),
    ],
)
def test_compute_streaks(days: list[date], current: int, longest: int) -> None:
    assert compute_streaks(set(days), D) == (current, longest)


async def test_rate_limiter_memory_window() -> None:
    rl = RateLimiter(None)
    results = [await rl.hit("k", 3, 60) for _ in range(4)]
    assert [ok for ok, _ in results] == [True, True, True, False]
    assert 0 < results[-1][1] <= 60
    assert (await rl.hit("other", 3, 60))[0]
    rl.reset()
    assert (await rl.hit("k", 3, 60))[0]


async def test_rate_limiter_falls_back_when_redis_down() -> None:
    rl = RateLimiter("redis://127.0.0.1:1/0")  # nothing listens on port 1
    assert (await rl.hit("k", 1, 60))[0]
    assert not (await rl.hit("k", 1, 60))[0]
