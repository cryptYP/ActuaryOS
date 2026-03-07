# Real-Time AI Streaming — Voice, Video & Text over WebRTC/WebSocket

You are an expert in building real-time AI systems that stream voice, video, and text interactions with sub-second latency. This skill covers WebRTC/WebSocket architectures, LiveKit Agents, OpenAI Realtime API, bidirectional audio/video streaming, and production deployment patterns.

## Architecture Overview

```
┌──────────────────────────────────────────────────────────────────┐
│                        Client (Browser/Mobile)                    │
│  Microphone ─► WebRTC ──┐                  ┌── WebRTC ─► Speaker │
│  Camera    ─► WebRTC ──┤                  ├── WebRTC ─► Display  │
│  Text      ─► WebSocket┤                  ├── WebSocket─► UI     │
└─────────────────────────┼──────────────────┼─────────────────────┘
                          ▼                  ▲
┌─────────────────────────────────────────────────────────────────┐
│                     Media Server / SFU                            │
│              (LiveKit / Janus / Mediasoup)                        │
├─────────┬───────────┬───────────┬────────────┬──────────────────┤
│   VAD   │    STT    │    LLM    │    TTS     │  Vision Model    │
│ (Silero)│ (Deepgram │ (Claude / │ (ElevenLabs│  (GPT-4o /       │
│         │  Whisper) │  GPT-4o)  │  OpenAI)   │   Gemini)        │
├─────────┴───────────┴───────────┴────────────┴──────────────────┤
│                    State / Memory / Tools                         │
│         Function Calling │ RAG │ Session History                  │
└─────────────────────────────────────────────────────────────────┘
```

## Approach 1: LiveKit Agents (Recommended for Production)

### Server-Side Agent

```python
from livekit.agents import AgentSession, Agent, RoomInputOptions
from livekit.agents.llm import ChatContext, ChatMessage
from livekit.plugins import openai, deepgram, silero, cartesia
import os

class RealtimeAssistant(Agent):
    """Production voice+video AI agent with tool calling."""

    def __init__(self):
        super().__init__(
            instructions="""You are a real-time AI assistant.
            You can see the user's video feed and hear their voice.
            Respond naturally and conversationally.
            Keep responses concise — under 3 sentences for voice.
            Use tools when the user asks for actions.""",
        )

    async def on_enter(self):
        self.session.generate_reply()

async def create_agent_session():
    session = AgentSession(
        stt=deepgram.STT(
            model="nova-2",
            language="en",
            interim_results=True,      # Show partial transcripts
            endpointing=300,           # ms of silence = end of utterance
        ),
        llm=openai.LLM(
            model="gpt-4o",
            temperature=0.7,
        ),
        tts=cartesia.TTS(
            model="sonic",
            voice="professional-narrator",
            speed=1.0,
            emotion=["neutral"],
        ),
        vad=silero.VAD.load(
            min_speech_duration=0.1,
            min_silence_duration=0.3,
        ),
    )

    await session.start(
        agent=RealtimeAssistant(),
        room_name="realtime-session",
    )
    return session
```

### LiveKit Agent with Vision (Camera Analysis)

```python
from livekit import rtc
import numpy as np

class VisionVoiceAgent(Agent):
    """Agent that sees user's camera AND hears their voice simultaneously."""

    def __init__(self):
        super().__init__(
            instructions="You can see and hear the user. Describe what you see when asked.",
        )
        self.latest_frame: np.ndarray | None = None

    async def on_enter(self):
        # Subscribe to video track
        room = self.session.room
        for participant in room.remote_participants.values():
            for track_pub in participant.track_publications.values():
                if track_pub.kind == rtc.TrackKind.KIND_VIDEO:
                    track = await track_pub.track
                    self._process_video(track)

    async def _process_video(self, track: rtc.VideoTrack):
        """Capture frames from user's camera."""
        stream = rtc.VideoStream(track)
        async for frame_event in stream:
            # Convert to numpy array (RGBA)
            buffer = frame_event.frame
            self.latest_frame = np.frombuffer(
                buffer.data, dtype=np.uint8
            ).reshape(buffer.height, buffer.width, 4)

    async def describe_view(self) -> str:
        """Analyze current camera frame with vision model."""
        if self.latest_frame is None:
            return "I can't see anything — is your camera on?"

        import cv2
        _, buffer = cv2.imencode('.jpg', self.latest_frame[:, :, :3])
        base64_img = base64.b64encode(buffer).decode()

        # Use GPT-4o for fast vision
        from openai import OpenAI
        client = OpenAI()
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_img}"}},
                    {"type": "text", "text": "Describe what you see concisely."},
                ],
            }],
            max_tokens=200,
        )
        return response.choices[0].message.content or ""
```

### Client-Side (React + LiveKit)

```tsx
"use client";
import {
  LiveKitRoom,
  useVoiceAssistant,
  BarVisualizer,
  RoomAudioRenderer,
  VoiceAssistantControlBar,
  useTrackTranscription,
} from "@livekit/components-react";
import { useCallback, useState } from "react";

export function RealtimeChat() {
  const [token, setToken] = useState<string>("");

  const fetchToken = useCallback(async () => {
    const res = await fetch("/api/livekit-token", { method: "POST" });
    const { token } = await res.json();
    setToken(token);
  }, []);

  if (!token) {
    return <button onClick={fetchToken}>Start Voice Chat</button>;
  }

  return (
    <LiveKitRoom
      serverUrl={process.env.NEXT_PUBLIC_LIVEKIT_URL}
      token={token}
      connectOptions={{ autoSubscribe: true }}
      audio={true}
      video={true}
    >
      <VoiceAssistantUI />
      <RoomAudioRenderer />
    </LiveKitRoom>
  );
}

function VoiceAssistantUI() {
  const { state, audioTrack, agentTranscriptions } = useVoiceAssistant();

  return (
    <div className="flex flex-col items-center gap-4">
      <div className="text-sm text-gray-500">
        {state === "listening" && "Listening..."}
        {state === "thinking" && "Thinking..."}
        {state === "speaking" && "Speaking..."}
      </div>

      {/* Audio visualizer */}
      <BarVisualizer
        state={state}
        barCount={5}
        trackRef={audioTrack}
        className="h-16 w-48"
      />

      {/* Live transcriptions */}
      <div className="max-h-64 overflow-y-auto w-full">
        {agentTranscriptions.map((seg, i) => (
          <p key={i} className="text-sm">{seg.text}</p>
        ))}
      </div>

      <VoiceAssistantControlBar />
    </div>
  );
}
```

## Approach 2: OpenAI Realtime API (WebSocket Direct)

```typescript
import WebSocket from "ws";

interface RealtimeSession {
  ws: WebSocket;
  conversationId: string;
}

async function createRealtimeSession(): Promise<RealtimeSession> {
  const ws = new WebSocket(
    "wss://api.openai.com/v1/realtime?model=gpt-4o-realtime-preview",
    {
      headers: {
        Authorization: `Bearer ${process.env.OPENAI_API_KEY}`,
        "OpenAI-Beta": "realtime=v1",
      },
    }
  );

  return new Promise((resolve, reject) => {
    ws.on("open", () => {
      // Configure session
      ws.send(JSON.stringify({
        type: "session.update",
        session: {
          modalities: ["text", "audio"],
          instructions: "You are a helpful real-time assistant.",
          voice: "nova",
          input_audio_format: "pcm16",
          output_audio_format: "pcm16",
          input_audio_transcription: { model: "whisper-1" },
          turn_detection: {
            type: "server_vad",
            threshold: 0.5,
            prefix_padding_ms: 300,
            silence_duration_ms: 500,
          },
          tools: [
            {
              type: "function",
              name: "search_knowledge_base",
              description: "Search the knowledge base for relevant information",
              parameters: {
                type: "object",
                properties: {
                  query: { type: "string", description: "Search query" },
                },
                required: ["query"],
              },
            },
          ],
        },
      }));

      resolve({ ws, conversationId: "" });
    });

    ws.on("error", reject);
  });
}

// Stream audio from microphone to Realtime API
function streamAudioToRealtime(ws: WebSocket, audioChunk: Buffer): void {
  ws.send(JSON.stringify({
    type: "input_audio_buffer.append",
    audio: audioChunk.toString("base64"),
  }));
}

// Handle responses
function handleRealtimeEvents(ws: WebSocket, handlers: {
  onTranscript?: (text: string) => void;
  onAudioDelta?: (audio: Buffer) => void;
  onToolCall?: (name: string, args: Record<string, unknown>) => Promise<string>;
  onError?: (error: Error) => void;
}): void {
  ws.on("message", async (data) => {
    const event = JSON.parse(data.toString());

    switch (event.type) {
      case "response.audio_transcript.delta":
        handlers.onTranscript?.(event.delta);
        break;

      case "response.audio.delta":
        handlers.onAudioDelta?.(Buffer.from(event.delta, "base64"));
        break;

      case "response.function_call_arguments.done":
        if (handlers.onToolCall) {
          const result = await handlers.onToolCall(event.name, JSON.parse(event.arguments));
          ws.send(JSON.stringify({
            type: "conversation.item.create",
            item: {
              type: "function_call_output",
              call_id: event.call_id,
              output: result,
            },
          }));
          ws.send(JSON.stringify({ type: "response.create" }));
        }
        break;

      case "error":
        handlers.onError?.(new Error(event.error.message));
        break;
    }
  });
}
```

## Approach 3: Custom WebSocket with Streaming LLM

```typescript
import { WebSocketServer, WebSocket } from "ws";
import Anthropic from "@anthropic-ai/sdk";

interface StreamingSession {
  id: string;
  ws: WebSocket;
  history: Array<{ role: "user" | "assistant"; content: string }>;
  audioQueue: Buffer[];
}

function createStreamingServer(port: number): void {
  const wss = new WebSocketServer({ port });
  const sessions = new Map<string, StreamingSession>();
  const anthropic = new Anthropic();

  wss.on("connection", (ws) => {
    const sessionId = crypto.randomUUID();
    const session: StreamingSession = {
      id: sessionId,
      ws,
      history: [],
      audioQueue: [],
    };
    sessions.set(sessionId, session);

    ws.on("message", async (data) => {
      const message = JSON.parse(data.toString());

      if (message.type === "audio") {
        // Transcribe incoming audio
        const transcript = await transcribeChunk(Buffer.from(message.data, "base64"));
        session.history.push({ role: "user", content: transcript });

        // Send transcript back to client
        ws.send(JSON.stringify({ type: "transcript", text: transcript }));

        // Stream LLM response
        await streamLLMResponse(session, anthropic);
      }

      if (message.type === "text") {
        session.history.push({ role: "user", content: message.text });
        await streamLLMResponse(session, anthropic);
      }
    });

    ws.on("close", () => sessions.delete(sessionId));
  });
}

async function streamLLMResponse(
  session: StreamingSession,
  anthropic: Anthropic
): Promise<void> {
  let fullResponse = "";

  // Stream text from Claude
  const stream = anthropic.messages.stream({
    model: "claude-sonnet-4-6",
    max_tokens: 1024,
    messages: session.history,
  });

  // Accumulate sentences for TTS chunking
  let sentenceBuffer = "";

  stream.on("text", async (text) => {
    fullResponse += text;
    sentenceBuffer += text;

    // Send text delta to client immediately
    session.ws.send(JSON.stringify({ type: "text_delta", text }));

    // When we hit a sentence boundary, generate TTS
    const sentenceEnd = sentenceBuffer.match(/[.!?]\s/);
    if (sentenceEnd) {
      const sentence = sentenceBuffer.slice(0, sentenceEnd.index! + 1);
      sentenceBuffer = sentenceBuffer.slice(sentenceEnd.index! + 2);

      // Generate speech for this sentence (non-blocking)
      generateAndSendSpeech(session, sentence);
    }
  });

  await stream.finalMessage();

  // Flush remaining text
  if (sentenceBuffer.trim()) {
    await generateAndSendSpeech(session, sentenceBuffer);
  }

  session.history.push({ role: "assistant", content: fullResponse });
}

async function generateAndSendSpeech(
  session: StreamingSession,
  text: string
): Promise<void> {
  const audioBuffer = await generateSpeechChunk(text);
  session.ws.send(JSON.stringify({
    type: "audio",
    data: audioBuffer.toString("base64"),
    text,
  }));
}
```

## Latency Optimization Patterns

### Sentence-Level TTS Streaming

```typescript
class StreamingTTSPipeline {
  private queue: string[] = [];
  private processing = false;

  async enqueueText(text: string): Promise<void> {
    this.queue.push(text);
    if (!this.processing) this.processQueue();
  }

  private async processQueue(): Promise<void> {
    this.processing = true;
    while (this.queue.length > 0) {
      const text = this.queue.shift()!;
      // Start TTS immediately — don't wait for full response
      const audio = await this.tts(text);
      this.onAudioReady(audio);
    }
    this.processing = false;
  }

  // Override these
  async tts(text: string): Promise<Buffer> { throw new Error("implement"); }
  onAudioReady(audio: Buffer): void { throw new Error("implement"); }
}
```

### Speculative Processing

```typescript
async function speculativeProcess(
  audioChunk: Buffer,
  previousContext: string
): Promise<void> {
  // Start transcription AND prepare context simultaneously
  const [transcript, contextEmbedding] = await Promise.all([
    transcribe(audioChunk),
    embedForRAG(previousContext),  // Pre-compute for likely follow-up
  ]);

  // Start LLM AND RAG retrieval simultaneously
  const [ragResults, _] = await Promise.all([
    searchVectorDB(contextEmbedding, transcript),
    prefetchTTSModel(),  // Warm up TTS connection
  ]);

  // Now generate response with RAG context already available
  await generateResponse(transcript, ragResults);
}
```

### Client-Side Audio Handling

```typescript
class AudioPipeline {
  private audioContext: AudioContext;
  private analyser: AnalyserNode;
  private playbackQueue: AudioBuffer[] = [];

  constructor() {
    this.audioContext = new AudioContext({ sampleRate: 24000 });
    this.analyser = this.audioContext.createAnalyser();
  }

  async startMicrophone(): Promise<MediaStream> {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        sampleRate: 24000,
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    });

    // Create processor for sending audio chunks
    const source = this.audioContext.createMediaStreamSource(stream);
    const processor = this.audioContext.createScriptProcessor(4096, 1, 1);

    processor.onaudioprocess = (event) => {
      const inputData = event.inputBuffer.getChannelData(0);
      // Convert float32 to int16 PCM
      const pcm16 = new Int16Array(inputData.length);
      for (let i = 0; i < inputData.length; i++) {
        pcm16[i] = Math.max(-32768, Math.min(32767, inputData[i] * 32768));
      }
      this.onAudioChunk(pcm16.buffer);
    };

    source.connect(processor);
    processor.connect(this.audioContext.destination);

    return stream;
  }

  async playAudioChunk(pcm16Data: ArrayBuffer): Promise<void> {
    const float32 = new Float32Array(pcm16Data.byteLength / 2);
    const int16 = new Int16Array(pcm16Data);
    for (let i = 0; i < int16.length; i++) {
      float32[i] = int16[i] / 32768;
    }

    const buffer = this.audioContext.createBuffer(1, float32.length, 24000);
    buffer.getChannelData(0).set(float32);

    const source = this.audioContext.createBufferSource();
    source.buffer = buffer;
    source.connect(this.audioContext.destination);
    source.start();
  }

  // Override this
  onAudioChunk(data: ArrayBuffer): void {}
}
```

## Interruption Handling

```python
class InterruptibleAgent(Agent):
    """Agent that handles user interruptions gracefully."""

    def __init__(self):
        super().__init__(instructions="You handle interruptions naturally.")
        self._current_response_id: str | None = None

    async def on_user_started_speaking(self, session: AgentSession):
        """User started talking — stop current output immediately."""
        if self._current_response_id:
            # Cancel current TTS playback
            await session.cancel_response(self._current_response_id)
            self._current_response_id = None

    async def on_agent_response_start(self, response_id: str, session: AgentSession):
        self._current_response_id = response_id

    async def on_agent_response_end(self, response_id: str, session: AgentSession):
        self._current_response_id = None
```

## Token/Connection Management

```typescript
// Next.js API route for LiveKit token generation
// src/app/api/livekit-token/route.ts
import { AccessToken } from "livekit-server-sdk";

export async function POST(req: Request): Promise<Response> {
  const { userId, roomName } = await req.json();

  const token = new AccessToken(
    process.env.LIVEKIT_API_KEY!,
    process.env.LIVEKIT_API_SECRET!,
    { identity: userId, ttl: "1h" }
  );

  token.addGrant({
    room: roomName,
    roomJoin: true,
    canPublish: true,
    canSubscribe: true,
    canPublishData: true,
  });

  return Response.json({ token: await token.toJwt() });
}
```

## Environment Variables

```bash
# LiveKit
LIVEKIT_URL=wss://your-project.livekit.cloud
LIVEKIT_API_KEY=API...
LIVEKIT_API_SECRET=...

# STT
DEEPGRAM_API_KEY=...

# LLM
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...

# TTS
ELEVENLABS_API_KEY=...
CARTESIA_API_KEY=...
```

## Anti-Patterns

- **NEVER** process audio synchronously on the main thread — use workers or async
- **NEVER** skip VAD (Voice Activity Detection) — it prevents unnecessary API calls
- **NEVER** send entire audio buffers — stream chunks (100-500ms)
- **NEVER** ignore echo cancellation — causes feedback loops
- **ALWAYS** implement graceful degradation (fallback to text if audio fails)
- **ALWAYS** handle WebSocket reconnection with exponential backoff
- **ALWAYS** set maximum session duration limits to prevent runaway costs
- **ALWAYS** implement interruption handling — users expect to be able to cut in
- **ALWAYS** buffer and sequence TTS output — out-of-order playback sounds broken
