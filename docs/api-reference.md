# API Reference

## NeroClient

The main client for sending metrics to Nero.

### Constructor

```python
NeroClient(
    api_key: str,
    endpoint: str = "http://localhost:3000/api/otlp/v1/metrics",
    export_interval_ms: int = 5000,
    service_name: str = "nero",
)
```

**Parameters:**

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `api_key` | `str` | Required | Your Nero API key for authentication |
| `endpoint` | `str` | `http://localhost:3000/api/otlp/v1/metrics` | OTLP HTTP endpoint URL |
| `export_interval_ms` | `int` | `5000` | Metric export interval in milliseconds |
| `service_name` | `str` | `nero` | Service name added to all metrics |

**Example:**

```python
client = NeroClient(
    api_key="nk_live_abc123",
    endpoint="https://api.nero.ai/otlp/v1/metrics",
    service_name="my-voice-agent",
)
```

---

### session()

Create or retrieve a session for scoped metric collection.

```python
session(
    session_id: str,
    tags: Optional[dict[str, str]] = None,
) -> Session
```

**Parameters:**

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `session_id` | `str` | Required | Unique identifier for the session |
| `tags` | `dict[str, str]` | `None` | Additional tags for all session metrics |

**Returns:** `Session` instance

**Example:**

```python
session = client.session(
    session_id="call-abc-123",
    tags={"agent": "support", "env": "production"}
)
```

!!! note
    Calling `session()` with the same `session_id` returns the existing session instance.

---

### histogram()

Record a histogram/distribution metric.

```python
histogram(
    name: str,
    value: float,
    tags: Optional[dict[str, str]] = None,
) -> None
```

**Parameters:**

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `name` | `str` | Required | Metric name (e.g., `llm.latency`) |
| `value` | `float` | Required | The value to record |
| `tags` | `dict[str, str]` | `None` | Additional tags/dimensions |

**Example:**

```python
client.histogram("http.request.duration", 150.5, tags={
    "endpoint": "/api/chat",
    "method": "POST",
})
```

---

### count()

Increment a counter metric.

```python
count(
    name: str,
    value: int = 1,
    tags: Optional[dict[str, str]] = None,
) -> None
```

**Parameters:**

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `name` | `str` | Required | Metric name (e.g., `requests.total`) |
| `value` | `int` | `1` | Amount to increment by |
| `tags` | `dict[str, str]` | `None` | Additional tags/dimensions |

**Example:**

```python
client.count("api.requests", tags={"status": "200"})
client.count("tokens.used", 1500, tags={"model": "gpt-4o"})
```

---

### gauge()

Record a gauge metric (point-in-time value).

```python
gauge(
    name: str,
    value: float,
    tags: Optional[dict[str, str]] = None,
) -> None
```

**Parameters:**

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `name` | `str` | Required | Metric name (e.g., `queue.depth`) |
| `value` | `float` | Required | Current value |
| `tags` | `dict[str, str]` | `None` | Additional tags/dimensions |

**Example:**

```python
client.gauge("connections.active", 42, tags={"pool": "main"})
```

!!! warning
    Due to OpenTelemetry's async gauge model, gauge values are sampled at export intervals. The latest value set before each export is reported.

---

### flush()

Force flush all pending metrics immediately.

```python
flush() -> None
```

**Example:**

```python
# Useful before shutdown or when you need metrics sent immediately
client.flush()
```

---

### shutdown()

Shutdown the client and flush remaining metrics.

```python
shutdown() -> None
```

**Example:**

```python
client.shutdown()
```

---

## Session

A scoped metric collector that automatically tags all metrics with session context.

### Properties

| Name | Type | Description |
|------|------|-------------|
| `session_id` | `str` | The session's unique identifier |

---

### histogram()

Record a histogram metric with session context.

```python
histogram(
    name: str,
    value: float,
    tags: Optional[dict[str, str]] = None,
) -> None
```

All metrics include `session.id` and any tags set when creating the session.

**Example:**

```python
session.histogram("llm.latency", 150.5, tags={"model": "gpt-4o"})
# Recorded with tags: {session.id: "call-123", agent: "support", model: "gpt-4o"}
```

---

### count()

Increment a counter metric with session context.

```python
count(
    name: str,
    value: int = 1,
    tags: Optional[dict[str, str]] = None,
) -> None
```

**Example:**

```python
session.count("turns")
session.count("tokens.used", 1500)
```

---

### gauge()

Record a gauge metric with session context.

```python
gauge(
    name: str,
    value: float,
    tags: Optional[dict[str, str]] = None,
) -> None
```

**Example:**

```python
session.gauge("pipeline.queue_depth", 5)
```

---

### measure()

Context manager to measure and record duration as a histogram.

```python
measure(
    name: str,
    tags: Optional[dict[str, str]] = None,
) -> ContextManager
```

Records duration in **milliseconds**.

**Example:**

```python
with session.measure("llm.latency", tags={"model": "gpt-4o"}):
    response = await llm.generate(prompt)
```

---

### timed()

Decorator to measure function duration.

```python
timed(
    name: str,
    tags: Optional[dict[str, str]] = None,
) -> Callable
```

Records duration in **milliseconds**.

**Example:**

```python
@session.timed("db.query")
def fetch_user(user_id: str):
    return db.execute("SELECT * FROM users WHERE id = ?", user_id)
```

---

## Metric Naming Conventions

Follow these conventions for consistent, queryable metrics:

### Format

```
<domain>.<measurement>[.<detail>]
```

### Examples

| Metric | Description |
|--------|-------------|
| `llm.latency` | LLM total response time |
| `llm.ttft` | LLM time to first token |
| `stt.latency` | Speech-to-text latency |
| `tts.ttfb` | Text-to-speech time to first byte |
| `e2e.latency` | End-to-end response latency |
| `turns` | Conversation turn count |
| `interruptions` | User interruption count |
| `tokens.input` | Input token count |
| `tokens.output` | Output token count |
| `errors` | Error count |

### Tag Naming

Use lowercase, dot-separated names:

```python
tags={
    "llm.model": "gpt-4o",
    "llm.provider": "openai",
    "stt.provider": "deepgram",
    "tts.provider": "elevenlabs",
    "env": "production",
}
```
