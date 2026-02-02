from __future__ import annotations

from typing import Optional
from opentelemetry import metrics
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource, SERVICE_NAME
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter

from .session import Session


class NeroClient:
    """Datadog-style metrics client using OpenTelemetry."""

    def __init__(
        self,
        api_key: str,
        endpoint: str = "http://localhost:3000/api/otlp/v1/metrics",
        export_interval_ms: int = 5000,
        service_name: str = "nero",
    ):
        self.api_key = api_key
        self.endpoint = endpoint
        self._sessions: dict[str, Session] = {}

        # Dynamic metric storage
        self._histograms: dict[str, metrics.Histogram] = {}
        self._counters: dict[str, metrics.Counter] = {}
        self._gauges: dict[str, metrics.ObservableGauge] = {}
        self._gauge_values: dict[str, tuple[float, dict[str, str]]] = {}

        # Configure OTLP exporter
        self._exporter = OTLPMetricExporter(
            endpoint=endpoint,
            headers={"x-api-key": api_key},
        )

        self._reader = PeriodicExportingMetricReader(
            self._exporter,
            export_interval_millis=export_interval_ms,
        )

        resource = Resource.create({SERVICE_NAME: service_name})

        self._meter_provider = MeterProvider(
            resource=resource,
            metric_readers=[self._reader],
        )
        metrics.set_meter_provider(self._meter_provider)

        self._meter = metrics.get_meter("nero", "0.1.0")

    def session(
        self,
        session_id: str,
        tags: Optional[dict[str, str]] = None,
    ) -> Session:
        """Create or retrieve a session for scoped metric collection."""
        if session_id not in self._sessions:
            self._sessions[session_id] = Session(
                client=self,
                session_id=session_id,
                tags=tags or {},
            )
        return self._sessions[session_id]

    def _get_histogram(self, name: str) -> metrics.Histogram:
        """Get or create a histogram metric."""
        if name not in self._histograms:
            self._histograms[name] = self._meter.create_histogram(
                name,
                unit="1",
                description=f"Histogram metric: {name}",
            )
        return self._histograms[name]

    def _get_counter(self, name: str) -> metrics.Counter:
        """Get or create a counter metric."""
        if name not in self._counters:
            self._counters[name] = self._meter.create_counter(
                name,
                unit="1",
                description=f"Counter metric: {name}",
            )
        return self._counters[name]

    def histogram(
        self,
        name: str,
        value: float,
        tags: Optional[dict[str, str]] = None,
    ) -> None:
        """Record a histogram/distribution metric.

        Use for: latencies, response times, sizes, durations.

        Example:
            client.histogram("http.request.duration", 150.5, tags={"endpoint": "/api/users"})
        """
        self._get_histogram(name).record(value, tags or {})

    def count(
        self,
        name: str,
        value: int = 1,
        tags: Optional[dict[str, str]] = None,
    ) -> None:
        """Increment a counter metric.

        Use for: request counts, error counts, events.

        Example:
            client.count("http.requests", tags={"method": "GET", "status": "200"})
            client.count("cache.hits", 5, tags={"cache": "redis"})
        """
        self._get_counter(name).add(value, tags or {})

    def gauge(
        self,
        name: str,
        value: float,
        tags: Optional[dict[str, str]] = None,
    ) -> None:
        """Record a gauge metric (point-in-time value).

        Use for: queue depth, active connections, memory usage.

        Note: Due to OTel's async gauge model, this stores the latest value
        which is reported on the next export interval.

        Example:
            client.gauge("queue.depth", 42, tags={"queue": "emails"})
        """
        tags = tags or {}
        key = f"{name}:{hash(frozenset(tags.items()))}"

        # Store value for async callback
        self._gauge_values[key] = (value, tags)

        # Create gauge if not exists
        if name not in self._gauges:

            def make_callback(metric_name: str):
                def callback(options):
                    for k, (val, t) in list(self._gauge_values.items()):
                        if k.startswith(f"{metric_name}:"):
                            yield metrics.Observation(val, t)

                return callback

            self._gauges[name] = self._meter.create_observable_gauge(
                name,
                callbacks=[make_callback(name)],
                unit="1",
                description=f"Gauge metric: {name}",
            )

    def flush(self) -> None:
        """Force flush all pending metrics."""
        self._reader.force_flush()

    def shutdown(self) -> None:
        """Shutdown and flush remaining metrics."""
        self._meter_provider.shutdown()

    def __enter__(self) -> "NeroClient":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.shutdown()
