from __future__ import annotations

import asyncio
from typing import Awaitable, Callable, TypeVar

T = TypeVar("T")


async def async_retry(
    func: Callable[[], Awaitable[T]],
    attempts: int = 3,
    sleep_seconds: float = 2.0,
) -> T:
    last_error: Exception | None = None
    for i in range(1, attempts + 1):
        try:
            return await func()
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if i == attempts:
                break
            await asyncio.sleep(sleep_seconds * i)
    raise RuntimeError(f"Operation failed after {attempts} retries: {last_error}") from last_error

