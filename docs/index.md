# Nero SDK

Observability SDK for voice AI agents. Track latencies, errors, and custom metrics with a simple Datadog-style API.

## Features

- **Simple API** - Familiar `histogram()`, `count()`, `gauge()` methods
- **Session scoping** - Automatically tag metrics by conversation session
- **OpenTelemetry native** - Uses OTLP for reliable metric export
- **Framework integrations** - First-class support for LiveKit and Pipecat

## Quick Example

```python
from nero import NeroClient

client = NeroClient(api_key="your-api-key")

# Create a session for a voice call
session = client.session("call-123", tags={"agent": "support"})

# Record metrics
session.histogram("llm.latency", 150.5, tags={"model": "gpt-4o"})
session.count("turns")

# Or use the context manager
with session.measure("llm.latency", tags={"model": "gpt-4o"}):
    response = await llm.generate(prompt)

client.shutdown()
```

## Installation

```bash
pip install nero
```

## Next Steps

- [Getting Started](getting-started.md) - Full setup guide
- [API Reference](api-reference.md) - Complete API documentation
- [Examples](examples.md) - Real-world usage patterns
