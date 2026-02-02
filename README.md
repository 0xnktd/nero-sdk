# Nero SDK

Observability SDK for voice AI agents. Track latencies, errors, and custom metrics with a simple Datadog-style API.

## Installation

```bash
pip install nero
```

For framework integrations:

```bash
# LiveKit Agents
pip install nero[livekit]

# Pipecat
pip install nero[pipecat]
```

## Quick Start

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

## Development Setup

### Prerequisites

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) (recommended) or pip

### Install Dependencies

```bash
# Using uv (recommended)
uv venv
source .venv/bin/activate  # Linux/macOS
# or: .venv\Scripts\activate  # Windows
uv pip install -e ".[dev]"

# Using pip
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### Run Tests

```bash
pytest
```

### Type Checking

```bash
pip install mypy
mypy src/nero
```

## Building Documentation

### Install Docs Dependencies

```bash
# Using uv
uv pip install -e ".[docs]"

# Using pip
pip install -e ".[docs]"
```

### Serve Locally

```bash
mkdocs serve
```

Open http://localhost:8000 to view the docs.

### Build Static Site

```bash
mkdocs build
```

Output is in the `site/` directory.

### Deploy to Read the Docs

1. Push your repo to GitHub
2. Connect at [readthedocs.org](https://readthedocs.org)
3. Add `.readthedocs.yaml` to your repo root:

```yaml
version: 2
build:
  os: ubuntu-22.04
  tools:
    python: "3.12"
mkdocs:
  configuration: mkdocs.yml
python:
  install:
    - method: pip
      path: .
      extra_requirements:
        - docs
```

## Running the Dashboard

The Nero dashboard receives metrics from the SDK. See the [neroai-dashboard](../neroai-dashboard) repo.

### Quick Start

```bash
cd ../neroai-dashboard

# Start ClickHouse
docker compose up -d

# Install dependencies
npm install

# Copy environment file
cp .env.example .env.local

# Start the dashboard
npm run dev
```

The dashboard runs at http://localhost:3000.

### Send Test Metrics

```python
from nero import NeroClient

client = NeroClient(
    api_key="test-key",
    endpoint="http://localhost:3000/api/otlp/v1/metrics",
)

session = client.session("test-session")
session.histogram("llm.latency", 150.0)
session.count("turns")

client.flush()  # Force send immediately
client.shutdown()
```

## Project Structure

```
neroai-py/
├── src/nero/
│   ├── __init__.py      # Public exports
│   ├── client.py        # NeroClient - main entry point
│   └── session.py       # Session - scoped metric collection
├── docs/
│   ├── index.md         # Documentation home
│   ├── getting-started.md
│   ├── api-reference.md
│   ├── examples.md
│   └── integrations/
│       ├── livekit.md
│       └── pipecat.md
├── tests/               # Test files
├── mkdocs.yml           # Documentation config
└── pyproject.toml       # Package config
```

## API Overview

### NeroClient

```python
client = NeroClient(
    api_key="your-key",
    endpoint="http://localhost:3000/api/otlp/v1/metrics",
    export_interval_ms=5000,
    service_name="my-agent",
)

# Global metrics
client.histogram("metric.name", value, tags={...})
client.count("metric.name", value, tags={...})
client.gauge("metric.name", value, tags={...})

# Cleanup
client.flush()     # Force export
client.shutdown()  # Shutdown and flush
```

### Session

```python
session = client.session("session-id", tags={"env": "prod"})

# All metrics auto-tagged with session.id
session.histogram("llm.latency", 150.0)
session.count("turns")
session.gauge("queue.depth", 5)

# Timing helpers
with session.measure("operation.duration"):
    do_something()

@session.timed("function.duration")
def my_function():
    pass
```

## License

MIT
