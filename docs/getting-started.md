# Getting Started

This guide will help you set up Nero SDK and start collecting metrics from your voice AI agent.

## Installation

```bash
pip install nero
```

For framework-specific integrations:

```bash
# LiveKit Agents
pip install nero[livekit]

# Pipecat
pip install nero[pipecat]
```

## Basic Setup

### 1. Initialize the Client

```python
from nero import NeroClient

client = NeroClient(
    api_key="your-api-key",
    endpoint="https://your-dashboard.com/api/otlp/v1/metrics",  # Optional
    service_name="my-voice-agent",  # Optional
)
```

| Parameter | Default | Description |
|-----------|---------|-------------|
| `api_key` | Required | Your Nero API key |
| `endpoint` | `http://localhost:3000/api/otlp/v1/metrics` | OTLP metrics endpoint |
| `export_interval_ms` | `5000` | How often to export metrics (ms) |
| `service_name` | `nero` | Service name tag for all metrics |

### 2. Record Metrics

You can record metrics directly on the client:

```python
# Histogram - for latencies, durations, sizes
client.histogram("http.request.duration", 150.5, tags={"endpoint": "/api"})

# Counter - for events, counts
client.count("requests.total", tags={"status": "200"})

# Gauge - for point-in-time values
client.gauge("connections.active", 42)
```

### 3. Use Sessions for Conversation Tracking

Sessions automatically tag all metrics with a `session.id`:

```python
# Create a session for each conversation
session = client.session(
    session_id="call-abc-123",
    tags={
        "agent": "customer-support",
        "customer_id": "user-456",
    }
)

# All metrics include session.id automatically
session.histogram("llm.latency", 120.5)
session.count("turns")
```

### 4. Shutdown

Always shutdown the client to flush remaining metrics:

```python
client.shutdown()
```

Or use a context manager:

```python
with NeroClient(api_key="your-key") as client:
    session = client.session("call-123")
    session.count("turns")
# Automatically flushes on exit
```

## Metric Types

### Histogram

Use for values you want to see distributions of:

- Latencies (LLM, STT, TTS, end-to-end)
- Response sizes
- Token counts
- Audio durations

```python
session.histogram("llm.latency", 150.5, tags={"model": "gpt-4o"})
session.histogram("audio.duration", 3.5, tags={"type": "user"})
```

### Counter

Use for things you want to count:

- Conversation turns
- Interruptions
- Errors
- API calls

```python
session.count("turns")
session.count("interruptions")
session.count("errors", tags={"type": "timeout"})
```

### Gauge

Use for point-in-time snapshots:

- Active connections
- Queue depth
- Memory usage

```python
session.gauge("connections.active", 5)
client.gauge("queue.depth", 100, tags={"queue": "high-priority"})
```

## Timing Helpers

### Context Manager

```python
with session.measure("llm.latency", tags={"model": "gpt-4o"}):
    response = await llm.generate(prompt)
# Automatically records duration in milliseconds
```

### Decorator

```python
@session.timed("db.query", tags={"table": "users"})
def fetch_user(user_id: str):
    return db.query(f"SELECT * FROM users WHERE id = {user_id}")
```

## Environment Variables

You can configure the client via environment variables:

```bash
export NERO_API_KEY=your-api-key
export NERO_ENDPOINT=https://your-dashboard.com/api/otlp/v1/metrics
```

```python
import os
from nero import NeroClient

client = NeroClient(
    api_key=os.environ["NERO_API_KEY"],
    endpoint=os.environ.get("NERO_ENDPOINT"),
)
```

## Next Steps

- See [API Reference](api-reference.md) for complete documentation
- Check [Examples](examples.md) for real-world patterns
- Set up [LiveKit](integrations/livekit.md) or [Pipecat](integrations/pipecat.md) integration
