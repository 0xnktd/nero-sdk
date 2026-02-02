from __future__ import annotations

import time
from typing import TYPE_CHECKING, Optional
from contextlib import contextmanager

if TYPE_CHECKING:
    from .client import NeroClient


class Session:
    """Scoped metric collection with automatic session tagging.

    All metrics recorded through a session automatically include
    the session.id tag and any custom tags set on creation.
    """

    def __init__(
        self,
        client: "NeroClient",
        session_id: str,
        tags: dict[str, str],
    ):
        self._client = client
        self.session_id = session_id
        self._base_tags = {
            "session.id": session_id,
            **tags,
        }

    def _merge_tags(self, extra: Optional[dict[str, str]] = None) -> dict[str, str]:
        """Merge base session tags with additional tags."""
        if not extra:
            return self._base_tags.copy()
        return {**self._base_tags, **extra}

    def histogram(
        self,
        name: str,
        value: float,
        tags: Optional[dict[str, str]] = None,
    ) -> None:
        """Record a histogram/distribution metric.

        Example:
            session.histogram("llm.latency", 150.5, tags={"model": "gpt-4o"})
        """
        self._client.histogram(name, value, self._merge_tags(tags))

    def count(
        self,
        name: str,
        value: int = 1,
        tags: Optional[dict[str, str]] = None,
    ) -> None:
        """Increment a counter metric.

        Example:
            session.count("turns")
            session.count("tokens.used", 150, tags={"model": "gpt-4o"})
        """
        self._client.count(name, value, self._merge_tags(tags))

    def gauge(
        self,
        name: str,
        value: float,
        tags: Optional[dict[str, str]] = None,
    ) -> None:
        """Record a gauge metric.

        Example:
            session.gauge("memory.usage", 1024.5)
        """
        self._client.gauge(name, value, self._merge_tags(tags))

    @contextmanager
    def measure(self, name: str, tags: Optional[dict[str, str]] = None):
        """Context manager to measure duration and record as histogram.

        Example:
            with session.measure("llm.latency", tags={"model": "gpt-4o"}):
                response = llm.generate(prompt)
        """
        start = time.perf_counter()
        try:
            yield
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000
            self.histogram(name, elapsed_ms, tags)

    def timed(self, name: str, tags: Optional[dict[str, str]] = None):
        """Decorator to measure function duration.

        Example:
            @session.timed("db.query", tags={"table": "users"})
            def fetch_users():
                return db.query("SELECT * FROM users")
        """

        def decorator(func):
            def wrapper(*args, **kwargs):
                with self.measure(name, tags):
                    return func(*args, **kwargs)

            return wrapper

        return decorator
