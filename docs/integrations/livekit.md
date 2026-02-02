# LiveKit Agents Integration

Instrument your LiveKit Agents voice pipelines with Nero.

## Installation

```bash
pip install nero[livekit]
```

Requires `livekit-agents>=1.0.0` and Python 3.10+.

## Basic Integration

The latest LiveKit Agents SDK uses `AgentSession` and `Agent` classes:

```python
from dotenv import load_dotenv

from livekit import agents
from livekit.agents import AgentSession, Agent, AgentServer
from livekit.plugins import silero
from livekit.plugins.turn_detector.multilingual import MultilingualModel

from nero import NeroClient

load_dotenv()

nero = NeroClient(api_key="your-api-key", service_name="livekit-agent")


class MyAgent(Agent):
    def __init__(self, session) -> None:
        super().__init__(
            instructions="You are a helpful voice assistant.",
        )
        self.nero_session = session


server = AgentServer()


@server.rtc_session()
async def entrypoint(ctx: agents.JobContext):
    await ctx.connect()

    # Create Nero session for this room
    session = nero.session(
        ctx.room.name,
        tags={
            "room": ctx.room.name,
            "stt": "deepgram",
            "llm": "gpt-4.1-mini",
            "tts": "cartesia",
        }
    )

    agent_session = AgentSession(
        stt="deepgram/nova-3",
        llm="openai/gpt-4.1-mini",
        tts="cartesia/sonic-3:default-voice-id",
        vad=silero.VAD.load(),
        turn_detection=MultilingualModel(),
    )

    await agent_session.start(
        room=ctx.room,
        agent=MyAgent(session),
    )

    await agent_session.generate_reply(
        instructions="Greet the user and offer assistance."
    )


if __name__ == "__main__":
    try:
        agents.cli.run_app(server)
    finally:
        nero.shutdown()
```

## Measuring Pipeline Latencies

Hook into agent session events to capture metrics:

```python
import time
from livekit.agents import AgentSession, Agent

class InstrumentedAgent(Agent):
    def __init__(self, nero_session) -> None:
        super().__init__(
            instructions="You are a helpful voice assistant.",
        )
        self.session = nero_session
        self._llm_start = None

    async def on_user_turn_completed(self, turn_ctx, new_message):
        """Called when user finishes speaking."""
        self.session.count("turns")
        self._llm_start = time.perf_counter()

    async def on_agent_speech_started(self):
        """Called when agent starts speaking."""
        if self._llm_start:
            e2e_ms = (time.perf_counter() - self._llm_start) * 1000
            self.session.histogram("e2e.latency", e2e_ms)

    async def on_agent_speech_interrupted(self):
        """Called when user interrupts agent."""
        self.session.count("interruptions")
```

## Using Plugin Models Directly

For more control, instantiate plugin models directly:

```python
from livekit.agents import AgentSession
from livekit.plugins import deepgram, openai, cartesia, silero

agent_session = AgentSession(
    stt=deepgram.STT(model="nova-3"),
    llm=openai.LLM(model="gpt-4.1-mini"),
    tts=cartesia.TTS(
        model="sonic-3",
        voice="default-voice-id",
    ),
    vad=silero.VAD.load(),
)
```

## Full Example with Metrics

```python
import time
from dotenv import load_dotenv

from livekit import agents
from livekit.agents import AgentSession, Agent, AgentServer
from livekit.plugins import deepgram, openai, cartesia, silero
from livekit.plugins.turn_detector.multilingual import MultilingualModel

from nero import NeroClient

load_dotenv()

nero = NeroClient(
    api_key="your-api-key",
    service_name="livekit-voice-agent",
)


class VoiceAgent(Agent):
    def __init__(self, nero_session) -> None:
        super().__init__(
            instructions="""You are a helpful voice AI assistant.
            Keep responses concise and conversational.""",
        )
        self.metrics = nero_session
        self._turn_start = None

    async def on_user_turn_completed(self, turn_ctx, new_message):
        self.metrics.count("turns")
        self.metrics.histogram(
            "user.speech.words",
            len(new_message.content.split()),
        )
        self._turn_start = time.perf_counter()

    async def on_agent_speech_started(self):
        if self._turn_start:
            latency_ms = (time.perf_counter() - self._turn_start) * 1000
            self.metrics.histogram("e2e.latency", latency_ms)

    async def on_agent_speech_interrupted(self):
        self.metrics.count("interruptions")

    async def on_agent_speech_completed(self):
        self.metrics.count("agent.responses")


server = AgentServer()


@server.rtc_session()
async def entrypoint(ctx: agents.JobContext):
    await ctx.connect()

    session = nero.session(
        ctx.room.name,
        tags={
            "room": ctx.room.name,
            "env": "production",
        }
    )

    agent_session = AgentSession(
        stt=deepgram.STT(model="nova-3"),
        llm=openai.LLM(model="gpt-4.1-mini"),
        tts=cartesia.TTS(model="sonic-3"),
        vad=silero.VAD.load(),
        turn_detection=MultilingualModel(),
    )

    await agent_session.start(
        room=ctx.room,
        agent=VoiceAgent(session),
    )

    await agent_session.generate_reply(
        instructions="Greet the user warmly."
    )


if __name__ == "__main__":
    try:
        agents.cli.run_app(server)
    finally:
        nero.shutdown()
```

## Metrics Collected

| Metric | Type | Description |
|--------|------|-------------|
| `turns` | counter | Conversation turns |
| `interruptions` | counter | User interruptions |
| `e2e.latency` | histogram | End-to-end response latency |
| `user.speech.words` | histogram | Words per user turn |
| `agent.responses` | counter | Agent responses completed |

## Resources

- [LiveKit Agents Documentation](https://docs.livekit.io/agents/)
- [LiveKit Agents GitHub](https://github.com/livekit/agents)
- [Voice AI Quickstart](https://docs.livekit.io/agents/quickstarts/voice-agent/)
