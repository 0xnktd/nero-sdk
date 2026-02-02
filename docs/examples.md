# Examples

Real-world usage patterns for common voice AI scenarios.

## Basic Voice Agent

```python
import asyncio
from nero import NeroClient

async def handle_call(call_id: str, user_audio: bytes):
    client = NeroClient(api_key="your-api-key")
    session = client.session(call_id, tags={"agent": "support"})

    try:
        # Measure STT
        with session.measure("stt.latency", tags={"provider": "deepgram"}):
            transcript = await stt.transcribe(user_audio)

        # Measure LLM
        with session.measure("llm.latency", tags={"model": "gpt-4o"}):
            response = await llm.generate(transcript)

        # Measure TTS
        with session.measure("tts.ttfb", tags={"provider": "elevenlabs"}):
            audio = await tts.synthesize(response)

        session.count("turns")
        return audio

    finally:
        client.shutdown()
```

## Tracking LLM Streaming

```python
import time
from nero import NeroClient

async def stream_llm_response(session, prompt: str):
    start = time.perf_counter()
    first_token_time = None
    tokens = 0

    async for chunk in llm.stream(prompt):
        if first_token_time is None:
            first_token_time = time.perf_counter()
            ttft_ms = (first_token_time - start) * 1000
            session.histogram("llm.ttft", ttft_ms, tags={"model": "gpt-4o"})

        tokens += 1
        yield chunk

    # Record total latency
    total_ms = (time.perf_counter() - start) * 1000
    session.histogram("llm.latency", total_ms, tags={"model": "gpt-4o"})
    session.count("tokens.output", tokens)
```

## Handling Interruptions

```python
class ConversationManager:
    def __init__(self, session):
        self.session = session
        self.is_speaking = False

    def on_agent_speaking(self):
        self.is_speaking = True

    def on_agent_done(self):
        self.is_speaking = False

    def on_user_speech_detected(self):
        if self.is_speaking:
            # User interrupted the agent
            self.session.count("interruptions")
            self.cancel_current_response()
```

## Error Tracking

```python
async def safe_llm_call(session, prompt: str):
    try:
        with session.measure("llm.latency"):
            return await llm.generate(prompt)
    except TimeoutError:
        session.count("errors", tags={"type": "timeout", "service": "llm"})
        raise
    except RateLimitError:
        session.count("errors", tags={"type": "rate_limit", "service": "llm"})
        raise
    except Exception as e:
        session.count("errors", tags={"type": "unknown", "service": "llm"})
        raise
```

## Multi-Provider Comparison

```python
async def compare_tts_providers(session, text: str):
    providers = ["elevenlabs", "playht", "cartesia"]

    for provider in providers:
        with session.measure("tts.ttfb", tags={"provider": provider}):
            audio = await tts_clients[provider].synthesize(text)

        session.histogram("tts.audio_length", len(audio), tags={"provider": provider})
```

## Session Metadata for Filtering

```python
# Add rich metadata for dashboard filtering
session = client.session(
    session_id=call_id,
    tags={
        "agent.name": "customer-support",
        "agent.version": "2.1.0",
        "customer.tier": "enterprise",
        "customer.region": "us-west",
        "llm.model": "gpt-4o",
        "stt.provider": "deepgram",
        "tts.provider": "elevenlabs",
        "env": "production",
    }
)
```

## Periodic Health Metrics

```python
import asyncio
from nero import NeroClient

async def report_health_metrics(client: NeroClient):
    """Background task to report system health."""
    while True:
        # Report queue depths
        client.gauge("queue.pending_calls", call_queue.qsize())
        client.gauge("queue.active_calls", len(active_calls))

        # Report resource usage
        client.gauge("memory.used_mb", get_memory_usage())
        client.gauge("cpu.percent", get_cpu_usage())

        await asyncio.sleep(10)
```

## Full Voice Agent Example

```python
import asyncio
import uuid
from nero import NeroClient

class VoiceAgent:
    def __init__(self, api_key: str):
        self.client = NeroClient(api_key=api_key, service_name="voice-agent")

    async def handle_call(self, call_id: str = None):
        call_id = call_id or str(uuid.uuid4())
        session = self.client.session(
            call_id,
            tags={
                "agent": "support",
                "env": "production",
            }
        )

        turn = 0

        try:
            while True:
                # Wait for user speech
                user_audio = await self.receive_audio()
                if user_audio is None:
                    break

                turn += 1

                # STT
                with session.measure("stt.latency", tags={"provider": "deepgram"}):
                    transcript = await self.stt.transcribe(user_audio)

                if not transcript:
                    continue

                # LLM
                start = asyncio.get_event_loop().time()
                first_token = None
                response_text = ""

                async for chunk in self.llm.stream(transcript):
                    if first_token is None:
                        first_token = asyncio.get_event_loop().time()
                        session.histogram(
                            "llm.ttft",
                            (first_token - start) * 1000,
                            tags={"model": "gpt-4o"}
                        )
                    response_text += chunk

                session.histogram(
                    "llm.latency",
                    (asyncio.get_event_loop().time() - start) * 1000,
                    tags={"model": "gpt-4o"}
                )

                # TTS
                with session.measure("tts.ttfb", tags={"provider": "elevenlabs"}):
                    audio = await self.tts.synthesize(response_text)

                await self.send_audio(audio)
                session.count("turns")

        except Exception as e:
            session.count("errors", tags={"type": type(e).__name__})
            raise

        finally:
            session.count("calls.completed")

    def shutdown(self):
        self.client.shutdown()


# Usage
async def main():
    agent = VoiceAgent(api_key="your-api-key")
    try:
        await agent.handle_call()
    finally:
        agent.shutdown()

asyncio.run(main())
```
