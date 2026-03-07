# Multimodal AI Pipeline — Cross-Modal Model Composition

You are an expert in building multimodal AI systems that combine text, vision, audio, video, and generative models into unified pipelines. This skill covers model selection, cross-modal data flow, embedding alignment, and production deployment across providers (OpenAI, Google, Anthropic, Replicate, HuggingFace).

## Architecture Overview

```
┌──────────────────────────────────────────────────────────────────────┐
│                     Multimodal Orchestrator                          │
│            (LangGraph / Custom Router / Model Gateway)               │
├─────────┬──────────┬───────────┬──────────┬──────────┬──────────────┤
│  Text   │  Vision  │  Audio    │  Video   │ Generate │  Embeddings  │
│         │          │           │          │          │              │
│ Claude  │ GPT-4o   │ Whisper   │ Gemini   │ DALL-E 3 │ CLIP         │
│ GPT-4o  │ Gemini   │ Deepgram  │ Twelve   │ Flux     │ CLAP         │
│ Gemini  │ Claude   │ ElevenLabs│ Labs     │ Suno     │ ImageBind    │
│ Llama   │ LLaVA    │ Bark/XTTS │ Runway   │ Kling    │ Unified      │
├─────────┴──────────┴───────────┴──────────┴──────────┴──────────────┤
│                    Shared Context / Memory Layer                     │
│         Vector DB (ChromaDB/Pinecone) + Conversation State           │
└──────────────────────────────────────────────────────────────────────┘
```

## Model Selection Matrix

### When to Use What

| Task | Primary | Fallback | Notes |
|------|---------|----------|-------|
| Text reasoning | Claude Opus/Sonnet | GPT-4o | Claude for nuance, GPT-4o for speed |
| Image understanding | GPT-4o / Gemini 2.5 Pro | Claude Sonnet | Gemini best for multi-image |
| Image generation | DALL-E 3 / Flux Pro | Stable Diffusion 3 | Flux for photorealism |
| Speech-to-text | Deepgram Nova-2 | Whisper large-v3 | Deepgram for real-time, Whisper for accuracy |
| Text-to-speech | ElevenLabs | OpenAI TTS | ElevenLabs for voice cloning |
| Video understanding | Gemini 2.5 Pro | Twelve Labs | Gemini handles long video natively |
| Video generation | Kling / Runway Gen-3 | Stable Video Diffusion | Kling for motion quality |
| Music generation | Suno v4 / Udio | MusicGen | Suno for full songs |
| Audio generation | ElevenLabs SFX | Bark | ElevenLabs for sound effects |
| Cross-modal embeddings | ImageBind | CLIP + CLAP | ImageBind aligns 6 modalities |

## Core Pipeline — Unified Multimodal Interface

```typescript
import Anthropic from "@anthropic-ai/sdk";
import OpenAI from "openai";
import { GoogleGenerativeAI } from "@google/generative-ai";

// Modality types
type Modality = "text" | "image" | "audio" | "video";

interface ModalInput {
  modality: Modality;
  data: string | Buffer;      // Text string, base64, or file path
  mimeType?: string;
  metadata?: Record<string, unknown>;
}

interface ModalOutput {
  modality: Modality;
  data: string | Buffer;
  mimeType: string;
  model: string;
  usage?: { inputTokens: number; outputTokens: number };
}

interface PipelineStep {
  name: string;
  inputModalities: Modality[];
  outputModality: Modality;
  processor: (inputs: ModalInput[]) => Promise<ModalOutput>;
}

class MultimodalPipeline {
  private steps: PipelineStep[] = [];
  private anthropic: Anthropic;
  private openai: OpenAI;
  private gemini: GoogleGenerativeAI;

  constructor() {
    this.anthropic = new Anthropic();
    this.openai = new OpenAI();
    this.gemini = new GoogleGenerativeAI(process.env.GEMINI_API_KEY!);
  }

  addStep(step: PipelineStep): this {
    this.steps.push(step);
    return this;
  }

  async run(inputs: ModalInput[]): Promise<ModalOutput[]> {
    const results: ModalOutput[] = [];
    let currentInputs = inputs;

    for (const step of this.steps) {
      // Filter inputs matching this step's expected modalities
      const stepInputs = currentInputs.filter(
        (i) => step.inputModalities.includes(i.modality)
      );

      const output = await step.processor(stepInputs);
      results.push(output);

      // Feed output as input to next step
      currentInputs = [
        ...currentInputs,
        { modality: output.modality, data: output.data, mimeType: output.mimeType },
      ];
    }

    return results;
  }
}
```

## Cross-Modal Processors

### Text + Image Understanding (Claude / GPT-4o)

```typescript
async function analyzeImageWithText(
  image: Buffer,
  prompt: string,
  provider: "anthropic" | "openai" = "anthropic"
): Promise<string> {
  const base64 = image.toString("base64");

  if (provider === "anthropic") {
    const anthropic = new Anthropic();
    const response = await anthropic.messages.create({
      model: "claude-sonnet-4-6",
      max_tokens: 4096,
      messages: [
        {
          role: "user",
          content: [
            {
              type: "image",
              source: { type: "base64", media_type: "image/png", data: base64 },
            },
            { type: "text", text: prompt },
          ],
        },
      ],
    });
    return response.content[0].type === "text" ? response.content[0].text : "";
  }

  // OpenAI fallback
  const openai = new OpenAI();
  const response = await openai.chat.completions.create({
    model: "gpt-4o",
    messages: [
      {
        role: "user",
        content: [
          { type: "image_url", image_url: { url: `data:image/png;base64,${base64}` } },
          { type: "text", text: prompt },
        ],
      },
    ],
  });
  return response.choices[0].message.content ?? "";
}
```

### Audio Transcription + Understanding

```typescript
import { createClient } from "@deepgram/sdk";

async function transcribeAndAnalyze(
  audioBuffer: Buffer,
  analysisPrompt: string
): Promise<{ transcript: string; analysis: string }> {
  // Step 1: Transcribe with Deepgram
  const deepgram = createClient(process.env.DEEPGRAM_API_KEY!);
  const { result } = await deepgram.listen.prerecorded.transcribeFile(audioBuffer, {
    model: "nova-2",
    smart_format: true,
    diarize: true,        // Speaker identification
    paragraphs: true,
    utterances: true,
    language: "en",
  });

  const transcript = result.results.channels[0].alternatives[0].paragraphs
    ?.transcript ?? "";

  // Step 2: Analyze transcript with Claude
  const anthropic = new Anthropic();
  const analysis = await anthropic.messages.create({
    model: "claude-sonnet-4-6",
    max_tokens: 4096,
    messages: [
      {
        role: "user",
        content: `${analysisPrompt}\n\nTranscript:\n${transcript}`,
      },
    ],
  });

  return {
    transcript,
    analysis: analysis.content[0].type === "text" ? analysis.content[0].text : "",
  };
}
```

### Video Understanding (Gemini)

```typescript
async function analyzeVideo(
  videoPath: string,
  prompt: string
): Promise<string> {
  const genai = new GoogleGenerativeAI(process.env.GEMINI_API_KEY!);
  const model = genai.getGenerativeModel({ model: "gemini-2.5-pro" });

  // Upload video file
  const fileManager = genai.getFileManager();
  const uploadResult = await fileManager.uploadFile(videoPath, {
    mimeType: "video/mp4",
  });

  // Wait for processing
  let file = uploadResult.file;
  while (file.state === "PROCESSING") {
    await new Promise((r) => setTimeout(r, 2000));
    file = await fileManager.getFile(file.name);
  }

  const result = await model.generateContent([
    { fileData: { mimeType: file.mimeType, fileUri: file.uri } },
    { text: prompt },
  ]);

  return result.response.text();
}
```

### Text-to-Speech with Voice Cloning

```typescript
async function generateSpeech(
  text: string,
  options: {
    provider?: "elevenlabs" | "openai";
    voiceId?: string;       // ElevenLabs voice ID or OpenAI voice name
    speed?: number;
    format?: "mp3" | "wav" | "opus";
  } = {}
): Promise<Buffer> {
  const { provider = "elevenlabs", speed = 1.0, format = "mp3" } = options;

  if (provider === "elevenlabs") {
    const response = await fetch(
      `https://api.elevenlabs.io/v1/text-to-speech/${options.voiceId ?? "pNInz6obpgDQGcFmaJgB"}`,
      {
        method: "POST",
        headers: {
          "xi-api-key": process.env.ELEVENLABS_API_KEY!,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          text,
          model_id: "eleven_multilingual_v2",
          voice_settings: { stability: 0.5, similarity_boost: 0.75, speed },
          output_format: `${format}_44100_128`,
        }),
      }
    );
    return Buffer.from(await response.arrayBuffer());
  }

  // OpenAI TTS
  const openai = new OpenAI();
  const response = await openai.audio.speech.create({
    model: "tts-1-hd",
    voice: (options.voiceId as "alloy" | "echo" | "fable" | "onyx" | "nova" | "shimmer") ?? "nova",
    input: text,
    speed,
    response_format: format,
  });
  return Buffer.from(await response.arrayBuffer());
}
```

## Cross-Modal Embedding Alignment

### CLIP + CLAP for Text-Image-Audio Search

```python
import torch
import open_clip
from transformers import ClapModel, ClapProcessor

class UnifiedEmbedder:
    """Embed text, images, and audio into aligned vector spaces."""

    def __init__(self):
        # CLIP for text-image alignment
        self.clip_model, _, self.clip_preprocess = open_clip.create_model_and_transforms(
            "ViT-B-32", pretrained="laion2b_s34b_b79k"
        )
        self.clip_tokenizer = open_clip.get_tokenizer("ViT-B-32")

        # CLAP for text-audio alignment
        self.clap_model = ClapModel.from_pretrained("laion/larger_clap_music")
        self.clap_processor = ClapProcessor.from_pretrained("laion/larger_clap_music")

    def embed_text_for_image(self, text: str) -> torch.Tensor:
        """Embed text into CLIP space (searchable against images)."""
        tokens = self.clip_tokenizer([text])
        with torch.no_grad():
            return self.clip_model.encode_text(tokens)

    def embed_image(self, image_path: str) -> torch.Tensor:
        """Embed image into CLIP space."""
        from PIL import Image
        img = self.clip_preprocess(Image.open(image_path)).unsqueeze(0)
        with torch.no_grad():
            return self.clip_model.encode_image(img)

    def embed_text_for_audio(self, text: str) -> torch.Tensor:
        """Embed text into CLAP space (searchable against audio)."""
        inputs = self.clap_processor(text=[text], return_tensors="pt")
        with torch.no_grad():
            return self.clap_model.get_text_features(**inputs)

    def embed_audio(self, audio_path: str) -> torch.Tensor:
        """Embed audio into CLAP space."""
        import librosa
        audio, sr = librosa.load(audio_path, sr=48000)
        inputs = self.clap_processor(audios=[audio], sampling_rate=sr, return_tensors="pt")
        with torch.no_grad():
            return self.clap_model.get_audio_features(**inputs)

    def cross_modal_search(
        self,
        query: str,
        candidates: list[dict],  # [{"path": "...", "modality": "image"|"audio"}]
        top_k: int = 5,
    ) -> list[dict]:
        """Search across images AND audio with a single text query."""
        results = []
        for candidate in candidates:
            if candidate["modality"] == "image":
                q_emb = self.embed_text_for_image(query)
                c_emb = self.embed_image(candidate["path"])
            else:
                q_emb = self.embed_text_for_audio(query)
                c_emb = self.embed_audio(candidate["path"])

            similarity = torch.cosine_similarity(q_emb, c_emb).item()
            results.append({**candidate, "similarity": similarity})

        results.sort(key=lambda x: x["similarity"], reverse=True)
        return results[:top_k]
```

### Storing Cross-Modal Embeddings in Vector DB

```typescript
import { ChromaClient } from "chromadb";

async function buildMultimodalIndex(items: Array<{
  id: string;
  modality: "text" | "image" | "audio";
  content: string;       // Text content or file path
  metadata: Record<string, string>;
}>) {
  const chroma = new ChromaClient();

  // Separate collections per embedding space
  const textImageCollection = await chroma.getOrCreateCollection({
    name: "clip_embeddings",
    metadata: { "hnsw:space": "cosine" },
  });

  const textAudioCollection = await chroma.getOrCreateCollection({
    name: "clap_embeddings",
    metadata: { "hnsw:space": "cosine" },
  });

  for (const item of items) {
    // Embeddings computed externally via CLIP/CLAP
    const embedding = await computeEmbedding(item);

    const collection =
      item.modality === "audio" ? textAudioCollection : textImageCollection;

    await collection.add({
      ids: [item.id],
      embeddings: [embedding],
      metadatas: [{ ...item.metadata, modality: item.modality }],
      documents: [item.modality === "text" ? item.content : item.metadata.description ?? ""],
    });
  }
}
```

## Composite Pipelines — Real-World Examples

### Video-to-Summary-to-Audio Pipeline

```typescript
async function videoToAudioSummary(videoPath: string): Promise<Buffer> {
  // 1. Extract understanding from video (Gemini)
  const videoAnalysis = await analyzeVideo(videoPath, `
    Analyze this video comprehensively. Provide:
    1. Scene-by-scene breakdown with timestamps
    2. Key visual elements and actions
    3. Any text visible on screen
    4. Audio/speech content description
    5. Overall narrative summary
    Return as structured JSON.
  `);

  // 2. Generate spoken summary (Claude)
  const anthropic = new Anthropic();
  const summaryResponse = await anthropic.messages.create({
    model: "claude-sonnet-4-6",
    max_tokens: 2048,
    messages: [{
      role: "user",
      content: `Convert this video analysis into a natural 60-second spoken briefing.
      Write it conversationally, not as a report. Include key moments and insights.

      Analysis: ${videoAnalysis}`,
    }],
  });

  const spokenScript = summaryResponse.content[0].type === "text"
    ? summaryResponse.content[0].text : "";

  // 3. Generate speech (ElevenLabs)
  return generateSpeech(spokenScript, {
    provider: "elevenlabs",
    speed: 0.95,
    format: "mp3",
  });
}
```

### Image + Audio Context → Rich Description

```typescript
async function describeSceneWithAmbientAudio(
  imagePath: string,
  audioPath: string
): Promise<string> {
  // Transcribe ambient audio
  const fs = await import("fs");
  const audioBuffer = fs.readFileSync(audioPath);
  const { transcript } = await transcribeAndAnalyze(audioBuffer, "");

  // Analyze image with audio context
  const imageBuffer = fs.readFileSync(imagePath);
  return analyzeImageWithText(
    imageBuffer,
    `Describe this scene in detail. You also have ambient audio from the scene:
    "${transcript}"

    Combine visual and audio cues to create a rich, immersive description.
    Note any correlations or contradictions between what's seen and heard.`
  );
}
```

### Document → Multilingual Audio Guide

```typescript
async function documentToMultilingualAudio(
  documentText: string,
  languages: string[] = ["en", "es", "fr", "ja"]
): Promise<Map<string, Buffer>> {
  const anthropic = new Anthropic();
  const results = new Map<string, Buffer>();

  // Generate spoken scripts in all languages simultaneously
  const translations = await Promise.all(
    languages.map(async (lang) => {
      const response = await anthropic.messages.create({
        model: "claude-sonnet-4-6",
        max_tokens: 4096,
        messages: [{
          role: "user",
          content: `Convert this document into a natural spoken guide in ${lang}.
          Adapt cultural references and idioms appropriately — don't just translate literally.
          Make it sound like a native speaker explaining the content conversationally.

          Document: ${documentText}`,
        }],
      });
      return {
        lang,
        script: response.content[0].type === "text" ? response.content[0].text : "",
      };
    })
  );

  // Generate audio for each language
  await Promise.all(
    translations.map(async ({ lang, script }) => {
      const audio = await generateSpeech(script, {
        provider: "elevenlabs",
        format: "mp3",
      });
      results.set(lang, audio);
    })
  );

  return results;
}
```

## Provider Abstraction Layer

```typescript
interface ModelProvider {
  name: string;
  textChat(messages: Message[], options?: ChatOptions): Promise<string>;
  analyzeImage?(image: Buffer, prompt: string): Promise<string>;
  analyzeVideo?(videoPath: string, prompt: string): Promise<string>;
  transcribeAudio?(audio: Buffer): Promise<string>;
  generateSpeech?(text: string): Promise<Buffer>;
  generateImage?(prompt: string): Promise<Buffer>;
  embedText?(text: string): Promise<number[]>;
  embedImage?(image: Buffer): Promise<number[]>;
}

class ProviderRegistry {
  private providers = new Map<string, ModelProvider>();
  private fallbackChain: string[] = [];

  register(provider: ModelProvider): void {
    this.providers.set(provider.name, provider);
  }

  setFallbackChain(chain: string[]): void {
    this.fallbackChain = chain;
  }

  async execute<T>(
    capability: keyof ModelProvider,
    ...args: unknown[]
  ): Promise<T> {
    for (const providerName of this.fallbackChain) {
      const provider = this.providers.get(providerName);
      if (!provider) continue;

      const method = provider[capability];
      if (typeof method !== "function") continue;

      try {
        return await (method as Function).apply(provider, args);
      } catch (error) {
        console.warn(`${providerName}.${capability} failed, trying next...`);
        continue;
      }
    }
    throw new Error(`All providers failed for ${capability}`);
  }
}
```

## Environment Variables

```bash
# LLM Providers
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...
GEMINI_API_KEY=AI...
REPLICATE_API_TOKEN=r8_...

# Audio
DEEPGRAM_API_KEY=...
ELEVENLABS_API_KEY=...

# Video
TWELVE_LABS_API_KEY=...
RUNWAY_API_KEY=...

# Embeddings / Vector DB
PINECONE_API_KEY=...
CHROMA_HOST=localhost
CHROMA_PORT=8000
```

## Anti-Patterns

- **NEVER** send raw audio/video to text-only models — always transcribe/describe first
- **NEVER** assume embedding spaces are aligned across providers — CLIP and CLAP have separate spaces
- **NEVER** hardcode model names — use env vars or config for easy swapping
- **NEVER** skip content moderation on generated outputs — check images, audio, video
- **ALWAYS** set timeouts on video/audio processing — they can be long-running
- **ALWAYS** validate MIME types before sending to model APIs
- **ALWAYS** implement retry with exponential backoff for model API calls
- **ALWAYS** log model usage (tokens, latency, cost) per request for observability
