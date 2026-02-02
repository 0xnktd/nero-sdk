# Pipecat Integration

Instrument your Pipecat voice pipelines with Nero.

## Installation

```bash
pip install nero[pipecat]
```

Requires `pipecat-ai>=0.1.0` and Python 3.10+ (3.12 recommended).

## Basic Pipeline Integration

```python
import os
from dotenv import load_dotenv

from pipecat.frames.frames import EndFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineTask
from pipecat.processors.aggregators.openai_llm_context import OpenAILLMContext
from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport
from pipecat.services.cartesia.tts import CartesiaTTSService
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.transports.daily.transport import DailyParams

from nero import NeroClient

load_dotenv(override=True)

nero = NeroClient(api_key=os.getenv("NERO_API_KEY"), service_name="pipecat-agent")

transport_params = {
    "daily": lambda: DailyParams(audio_out_enabled=True, audio_in_enabled=True),
    "webrtc": lambda: TransportParams(audio_out_enabled=True, audio_in_enabled=True),
}


async def run_bot(transport: BaseTransport, runner_args: RunnerArguments):
    session = nero.session(
        "pipecat-session",
        tags={"stt": "deepgram", "llm": "gpt-4o", "tts": "cartesia"},
    )

    stt = DeepgramSTTService(api_key=os.getenv("DEEPGRAM_API_KEY"))

    llm = OpenAILLMService(
        api_key=os.getenv("OPENAI_API_KEY"),
        model="gpt-4o",
    )

    tts = CartesiaTTSService(
        api_key=os.getenv("CARTESIA_API_KEY"),
        voice_id="your-voice-id",
    )

    # Context aggregator manages conversation turns
    context = OpenAILLMContext(
        messages=[{"role": "system", "content": "You are a helpful assistant."}]
    )
    context_aggregator = llm.create_context_aggregator(context)

    pipeline = Pipeline([
        transport.input(),
        stt,
        context_aggregator.user(),
        llm,
        tts,
        transport.output(),
        context_aggregator.assistant(),
    ])

    task = PipelineTask(
        pipeline,
        idle_timeout_secs=runner_args.pipeline_idle_timeout_secs,
    )

    @transport.event_handler("on_client_connected")
    async def on_connected(transport, client):
        session.count("calls.started")

    @transport.event_handler("on_client_disconnected")
    async def on_disconnected(transport, client):
        session.count("calls.completed")
        await task.queue_frame(EndFrame())

    runner = PipelineRunner(handle_sigint=runner_args.handle_sigint)
    await runner.run(task)


async def bot(runner_args: RunnerArguments):
    transport = await create_transport(runner_args, transport_params)
    await run_bot(transport, runner_args)


if __name__ == "__main__":
    try:
        from pipecat.runner.run import main
        main()
    finally:
        nero.shutdown()
```

## Metrics Frame Processor

Create a custom processor to capture latency metrics:

```python
import time
from pipecat.frames.frames import (
    Frame,
    TranscriptionFrame,
    LLMFullResponseStartFrame,
    LLMFullResponseEndFrame,
    TTSStartedFrame,
    TTSAudioRawFrame,
    UserStartedSpeakingFrame,
    UserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor


class NeroMetricsProcessor(FrameProcessor):
    """Captures pipeline latency metrics for Nero."""

    def __init__(self, session):
        super().__init__()
        self.session = session
        self._user_stop_time = None
        self._llm_start = None
        self._tts_start = None
        self._first_tts_audio = False

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)

        # Track when user stops speaking
        if isinstance(frame, UserStoppedSpeakingFrame):
            self._user_stop_time = time.perf_counter()

        # Track transcription (STT complete)
        if isinstance(frame, TranscriptionFrame):
            self.session.count("turns")
            if self._user_stop_time:
                stt_latency = (time.perf_counter() - self._user_stop_time) * 1000
                self.session.histogram("stt.latency", stt_latency)

        # Track LLM start
        if isinstance(frame, LLMFullResponseStartFrame):
            self._llm_start = time.perf_counter()

        # Track LLM end
        if isinstance(frame, LLMFullResponseEndFrame):
            if self._llm_start:
                latency_ms = (time.perf_counter() - self._llm_start) * 1000
                self.session.histogram("llm.latency", latency_ms)
                self._llm_start = None

        # Track TTS start
        if isinstance(frame, TTSStartedFrame):
            self._tts_start = time.perf_counter()
            self._first_tts_audio = False

        # Track TTS first byte
        if isinstance(frame, TTSAudioRawFrame):
            if self._tts_start and not self._first_tts_audio:
                self._first_tts_audio = True
                ttfb_ms = (time.perf_counter() - self._tts_start) * 1000
                self.session.histogram("tts.ttfb", ttfb_ms)

            # Track E2E latency (user stop to first audio)
            if self._user_stop_time and self._first_tts_audio:
                e2e_ms = (time.perf_counter() - self._user_stop_time) * 1000
                self.session.histogram("e2e.latency", e2e_ms)
                self._user_stop_time = None

        await self.push_frame(frame, direction)


class InterruptionTracker(FrameProcessor):
    """Tracks user interruptions."""

    def __init__(self, session):
        super().__init__()
        self.session = session
        self._bot_speaking = False

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)

        if isinstance(frame, TTSStartedFrame):
            self._bot_speaking = True

        if isinstance(frame, UserStartedSpeakingFrame):
            if self._bot_speaking:
                self.session.count("interruptions")
                self._bot_speaking = False

        await self.push_frame(frame, direction)
```

## Using the Metrics Processor

Add the processor to your pipeline:

```python
session = nero.session("call-123")
metrics = NeroMetricsProcessor(session)
interruptions = InterruptionTracker(session)

pipeline = Pipeline([
    transport.input(),
    interruptions,        # Track interruptions early
    stt,
    metrics,              # Capture STT latency
    context_aggregator.user(),
    llm,
    metrics,              # Capture LLM latency
    tts,
    metrics,              # Capture TTS latency
    transport.output(),
    context_aggregator.assistant(),
])
```

## Full Example

```python
import os
import time
from dotenv import load_dotenv
from loguru import logger

from pipecat.frames.frames import EndFrame, Frame, TTSSpeakFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineTask
from pipecat.processors.aggregators.openai_llm_context import OpenAILLMContext
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport
from pipecat.services.cartesia.tts import CartesiaTTSService
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.transports.daily.transport import DailyParams

from nero import NeroClient

load_dotenv(override=True)

nero = NeroClient(
    api_key=os.getenv("NERO_API_KEY"),
    service_name="pipecat-voice-agent",
)

transport_params = {
    "daily": lambda: DailyParams(
        audio_out_enabled=True,
        audio_in_enabled=True,
        vad_enabled=True,
    ),
    "webrtc": lambda: TransportParams(
        audio_out_enabled=True,
        audio_in_enabled=True,
    ),
}


async def run_bot(transport: BaseTransport, runner_args: RunnerArguments):
    room_id = runner_args.room_url or "local-session"

    session = nero.session(
        room_id,
        tags={
            "stt": "deepgram",
            "llm": "gpt-4o",
            "tts": "cartesia",
            "env": os.getenv("ENV", "development"),
        }
    )

    # Initialize services
    stt = DeepgramSTTService(api_key=os.getenv("DEEPGRAM_API_KEY"))

    llm = OpenAILLMService(
        api_key=os.getenv("OPENAI_API_KEY"),
        model="gpt-4o",
    )

    tts = CartesiaTTSService(
        api_key=os.getenv("CARTESIA_API_KEY"),
        voice_id="71a7ad14-091c-4e8e-a314-022ece01c121",
    )

    # Context for conversation
    context = OpenAILLMContext(
        messages=[{
            "role": "system",
            "content": "You are a helpful voice assistant. Keep responses brief.",
        }]
    )
    context_aggregator = llm.create_context_aggregator(context)

    # Metrics processors
    metrics = NeroMetricsProcessor(session)
    interruptions = InterruptionTracker(session)

    # Build pipeline
    pipeline = Pipeline([
        transport.input(),
        interruptions,
        stt,
        metrics,
        context_aggregator.user(),
        llm,
        metrics,
        tts,
        metrics,
        transport.output(),
        context_aggregator.assistant(),
    ])

    task = PipelineTask(
        pipeline,
        idle_timeout_secs=runner_args.pipeline_idle_timeout_secs,
    )

    @transport.event_handler("on_client_connected")
    async def on_connected(transport, client):
        logger.info(f"Client connected: {client}")
        session.count("calls.started")
        # Greet the user
        await task.queue_frames([
            TTSSpeakFrame("Hello! How can I help you today?")
        ])

    @transport.event_handler("on_client_disconnected")
    async def on_disconnected(transport, client):
        logger.info(f"Client disconnected: {client}")
        session.count("calls.completed")
        await task.queue_frame(EndFrame())

    runner = PipelineRunner(handle_sigint=runner_args.handle_sigint)
    await runner.run(task)


async def bot(runner_args: RunnerArguments):
    """Entry point for Pipecat Cloud."""
    transport = await create_transport(runner_args, transport_params)
    await run_bot(transport, runner_args)


if __name__ == "__main__":
    try:
        from pipecat.runner.run import main
        main()
    finally:
        nero.shutdown()
```

## Metrics Collected

| Metric | Type | Description |
|--------|------|-------------|
| `stt.latency` | histogram | Speech-to-text processing time |
| `llm.latency` | histogram | Full LLM response time |
| `tts.ttfb` | histogram | Time to first TTS audio byte |
| `e2e.latency` | histogram | User stop to first audio |
| `turns` | counter | Conversation turns |
| `interruptions` | counter | User interruptions |
| `calls.started` | counter | Calls started |
| `calls.completed` | counter | Calls completed |

## Resources

- [Pipecat Documentation](https://docs.pipecat.ai/)
- [Pipecat GitHub](https://github.com/pipecat-ai/pipecat)
- [Pipecat Examples](https://github.com/pipecat-ai/pipecat-examples)
- [Pipeline Guide](https://docs.pipecat.ai/guides/learn/pipeline)
