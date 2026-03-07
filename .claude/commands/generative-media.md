# Generative Media — Image, Video, Audio & Music Generation Pipelines

You are an expert in building generative media systems that produce images, videos, audio, and music using AI models. This skill covers prompt engineering for generation, model APIs (DALL-E, Flux, Stable Diffusion, Runway, Kling, Suno, ElevenLabs), post-processing pipelines, and production integration.

## Architecture Overview

```
┌──────────────────────────────────────────────────────────────────┐
│                    Generative Media Pipeline                      │
├──────────┬──────────┬───────────┬──────────┬────────────────────┤
│  Image   │  Video   │  Audio    │  Music   │  3D / Spatial      │
│          │          │           │          │                     │
│ DALL-E 3 │ Runway   │ ElevenLabs│ Suno v4  │ Meshy              │
│ Flux Pro │ Kling    │ Bark      │ Udio     │ TripoSR            │
│ SD 3.5   │ Pika     │ OpenAI    │ MusicGen │ Point-E            │
│ Midj API │ Luma     │ Cartesia  │ Stable   │ Gaussian Splat     │
│ Ideogram │ Minimax  │ PlayHT    │ Audio    │                     │
├──────────┴──────────┴───────────┴──────────┴────────────────────┤
│                    Post-Processing & Composition                  │
│    ffmpeg │ Sharp │ Canvas API │ Web Audio │ Tone.js             │
├─────────────────────────────────────────────────────────────────┤
│                    Storage & Delivery                             │
│    Vercel Blob │ S3 │ Cloudflare R2 │ CDN │ Streaming            │
└─────────────────────────────────────────────────────────────────┘
```

## Image Generation

### DALL-E 3 (Best for Instruction Following)

```typescript
import OpenAI from "openai";

interface ImageGenOptions {
  prompt: string;
  style?: "natural" | "vivid";
  size?: "1024x1024" | "1792x1024" | "1024x1792";
  quality?: "standard" | "hd";
  n?: number;
}

async function generateImageDALLE(options: ImageGenOptions): Promise<Buffer[]> {
  const openai = new OpenAI();

  const response = await openai.images.generate({
    model: "dall-e-3",
    prompt: options.prompt,
    style: options.style ?? "natural",
    size: options.size ?? "1024x1024",
    quality: options.quality ?? "hd",
    n: options.n ?? 1,
    response_format: "b64_json",
  });

  return response.data.map((img) => Buffer.from(img.b64_json!, "base64"));
}
```

### Flux Pro (Best for Photorealism via Replicate)

```typescript
import Replicate from "replicate";

async function generateImageFlux(
  prompt: string,
  options: {
    aspectRatio?: "1:1" | "16:9" | "9:16" | "4:3" | "3:4";
    steps?: number;
    guidance?: number;
    seed?: number;
  } = {}
): Promise<Buffer> {
  const replicate = new Replicate();

  const output = await replicate.run("black-forest-labs/flux-1.1-pro", {
    input: {
      prompt,
      aspect_ratio: options.aspectRatio ?? "1:1",
      num_inference_steps: options.steps ?? 28,
      guidance_scale: options.guidance ?? 3.5,
      seed: options.seed,
      output_format: "png",
    },
  });

  // Replicate returns a URL
  const response = await fetch(output as string);
  return Buffer.from(await response.arrayBuffer());
}
```

### Stable Diffusion 3.5 (Best for Control/ControlNet)

```typescript
async function generateImageSD(
  prompt: string,
  options: {
    negativePrompt?: string;
    controlImage?: Buffer;       // For ControlNet
    controlType?: "canny" | "depth" | "pose" | "scribble";
    strength?: number;           // 0-1, for img2img
    steps?: number;
    cfgScale?: number;
    seed?: number;
    width?: number;
    height?: number;
  } = {}
): Promise<Buffer> {
  const replicate = new Replicate();

  const input: Record<string, unknown> = {
    prompt,
    negative_prompt: options.negativePrompt ?? "blurry, low quality, distorted",
    num_inference_steps: options.steps ?? 30,
    guidance_scale: options.cfgScale ?? 7.5,
    width: options.width ?? 1024,
    height: options.height ?? 1024,
    seed: options.seed,
    output_format: "png",
  };

  if (options.controlImage) {
    input.control_image = `data:image/png;base64,${options.controlImage.toString("base64")}`;
    input.control_type = options.controlType ?? "canny";
    input.control_strength = options.strength ?? 0.8;
  }

  const output = await replicate.run(
    "stability-ai/stable-diffusion-3.5-large",
    { input }
  );

  const response = await fetch(output as string);
  return Buffer.from(await response.arrayBuffer());
}
```

### Image-to-Image Transformation

```typescript
async function imageToImage(
  sourceImage: Buffer,
  prompt: string,
  strength: number = 0.7  // 0 = identical, 1 = completely new
): Promise<Buffer> {
  const replicate = new Replicate();

  const output = await replicate.run("stability-ai/stable-diffusion-3.5-large", {
    input: {
      prompt,
      image: `data:image/png;base64,${sourceImage.toString("base64")}`,
      prompt_strength: strength,
      num_inference_steps: 30,
      output_format: "png",
    },
  });

  const response = await fetch(output as string);
  return Buffer.from(await response.arrayBuffer());
}
```

### Prompt Engineering for Image Generation

```typescript
function buildImagePrompt(config: {
  subject: string;
  style?: string;
  mood?: string;
  lighting?: string;
  camera?: string;
  details?: string[];
}): string {
  const parts: string[] = [];

  // Subject first
  parts.push(config.subject);

  // Style
  if (config.style) parts.push(config.style);

  // Mood/atmosphere
  if (config.mood) parts.push(`${config.mood} atmosphere`);

  // Lighting
  if (config.lighting) parts.push(`${config.lighting} lighting`);

  // Camera/composition
  if (config.camera) parts.push(config.camera);

  // Additional details
  if (config.details) parts.push(...config.details);

  return parts.join(", ");
}

// Example:
// buildImagePrompt({
//   subject: "a futuristic city skyline at sunset",
//   style: "digital art, concept art",
//   mood: "cyberpunk, neon",
//   lighting: "golden hour, volumetric",
//   camera: "wide angle, dramatic perspective",
//   details: ["flying cars", "holographic billboards", "8k, highly detailed"],
// })
```

## Video Generation

### Runway Gen-3 Alpha

```typescript
async function generateVideoRunway(
  prompt: string,
  options: {
    duration?: 5 | 10;
    referenceImage?: Buffer;  // First frame
    aspectRatio?: "16:9" | "9:16" | "1:1";
  } = {}
): Promise<Buffer> {
  const response = await fetch("https://api.runwayml.com/v1/generations", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${process.env.RUNWAY_API_KEY}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      model: "gen3a_turbo",
      prompt,
      duration: options.duration ?? 5,
      ratio: options.aspectRatio ?? "16:9",
      ...(options.referenceImage && {
        image: `data:image/png;base64,${options.referenceImage.toString("base64")}`,
      }),
    }),
  });

  const { id } = await response.json();

  // Poll for completion
  return pollForResult(id, "https://api.runwayml.com/v1/generations");
}
```

### Kling (Best Motion Quality via Replicate)

```typescript
async function generateVideoKling(
  prompt: string,
  options: {
    referenceImage?: Buffer;
    duration?: number;          // seconds
    mode?: "standard" | "professional";
  } = {}
): Promise<Buffer> {
  const replicate = new Replicate();

  const input: Record<string, unknown> = {
    prompt,
    duration: options.duration ?? 5,
    mode: options.mode ?? "standard",
  };

  if (options.referenceImage) {
    input.image = `data:image/png;base64,${options.referenceImage.toString("base64")}`;
  }

  const output = await replicate.run("kling-ai/kling-v1.6-standard", { input });

  const response = await fetch(output as string);
  return Buffer.from(await response.arrayBuffer());
}
```

### Image-to-Video (Animate a Still Image)

```typescript
async function animateImage(
  image: Buffer,
  motionPrompt: string,
  provider: "runway" | "kling" | "luma" = "runway"
): Promise<Buffer> {
  switch (provider) {
    case "runway":
      return generateVideoRunway(motionPrompt, { referenceImage: image });
    case "kling":
      return generateVideoKling(motionPrompt, { referenceImage: image });
    case "luma": {
      const replicate = new Replicate();
      const output = await replicate.run("luma/dream-machine", {
        input: {
          image: `data:image/png;base64,${image.toString("base64")}`,
          prompt: motionPrompt,
        },
      });
      const response = await fetch(output as string);
      return Buffer.from(await response.arrayBuffer());
    }
  }
}
```

## Audio Generation

### Voice Synthesis (ElevenLabs)

```typescript
async function synthesizeVoice(
  text: string,
  options: {
    voiceId?: string;
    modelId?: string;
    stability?: number;        // 0-1
    similarityBoost?: number;  // 0-1
    style?: number;            // 0-1
    speed?: number;            // 0.5-2.0
  } = {}
): Promise<Buffer> {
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
        model_id: options.modelId ?? "eleven_multilingual_v2",
        voice_settings: {
          stability: options.stability ?? 0.5,
          similarity_boost: options.similarityBoost ?? 0.75,
          style: options.style ?? 0.0,
          speed: options.speed ?? 1.0,
        },
      }),
    }
  );

  return Buffer.from(await response.arrayBuffer());
}
```

### Voice Cloning

```typescript
async function cloneVoice(
  name: string,
  audioSamples: Buffer[],  // 1-25 audio clips of the voice
  description?: string
): Promise<string> {
  const formData = new FormData();
  formData.append("name", name);
  if (description) formData.append("description", description);

  for (let i = 0; i < audioSamples.length; i++) {
    formData.append("files", new Blob([audioSamples[i]], { type: "audio/mpeg" }), `sample_${i}.mp3`);
  }

  const response = await fetch("https://api.elevenlabs.io/v1/voices/add", {
    method: "POST",
    headers: { "xi-api-key": process.env.ELEVENLABS_API_KEY! },
    body: formData,
  });

  const { voice_id } = await response.json();
  return voice_id;  // Use this voiceId in synthesizeVoice()
}
```

### Sound Effects Generation

```typescript
async function generateSoundEffect(
  description: string,
  durationSeconds: number = 5
): Promise<Buffer> {
  const response = await fetch("https://api.elevenlabs.io/v1/sound-generation", {
    method: "POST",
    headers: {
      "xi-api-key": process.env.ELEVENLABS_API_KEY!,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      text: description,
      duration_seconds: durationSeconds,
    }),
  });

  return Buffer.from(await response.arrayBuffer());
}
```

## Music Generation

### Suno v4 (Full Song Generation)

```typescript
async function generateSong(options: {
  prompt: string;           // Song description
  lyrics?: string;          // Custom lyrics (or auto-generate)
  style?: string;           // "pop rock", "lo-fi hip hop", "orchestral"
  instrumental?: boolean;   // No vocals
  duration?: number;        // Target duration in seconds
}): Promise<{ audioUrl: string; lyrics: string; metadata: Record<string, unknown> }> {
  // Suno API via their REST endpoint or Replicate
  const replicate = new Replicate();

  const output = await replicate.run("suno-ai/suno-v4", {
    input: {
      prompt: options.prompt,
      lyrics: options.lyrics ?? "",
      style: options.style ?? "",
      instrumental: options.instrumental ?? false,
      duration: options.duration ?? 120,
    },
  });

  return output as { audioUrl: string; lyrics: string; metadata: Record<string, unknown> };
}
```

### MusicGen (Open Source, Self-Hostable)

```python
from audiocraft.models import MusicGen

def generate_music(
    description: str,
    duration_seconds: float = 30,
    temperature: float = 1.0,
    top_k: int = 250,
    melody_audio: str | None = None,  # Path to melody reference
) -> bytes:
    """Generate music from text description."""
    model = MusicGen.get_pretrained("facebook/musicgen-large")
    model.set_generation_params(
        duration=duration_seconds,
        temperature=temperature,
        top_k=top_k,
    )

    if melody_audio:
        import torchaudio
        melody, sr = torchaudio.load(melody_audio)
        wav = model.generate_with_chroma(
            descriptions=[description],
            melody_wavs=melody,
            melody_sample_rate=sr,
        )
    else:
        wav = model.generate(descriptions=[description])

    # Convert to bytes
    import io
    buffer = io.BytesIO()
    torchaudio.save(buffer, wav[0].cpu(), model.sample_rate, format="mp3")
    return buffer.getvalue()
```

## Post-Processing & Composition

### Video Composition with ffmpeg

```typescript
import { execSync } from "child_process";
import { writeFileSync, mkdtempSync } from "fs";
import path from "path";

function composeVideoWithAudio(
  videoBuffer: Buffer,
  audioBuffer: Buffer,
  options: {
    fadeIn?: number;       // seconds
    fadeOut?: number;
    overlayText?: string;
    outputFormat?: "mp4" | "webm";
  } = {}
): Buffer {
  const tmpDir = mkdtempSync("/tmp/compose-");
  const videoPath = path.join(tmpDir, "video.mp4");
  const audioPath = path.join(tmpDir, "audio.mp3");
  const outputPath = path.join(tmpDir, `output.${options.outputFormat ?? "mp4"}`);

  writeFileSync(videoPath, videoBuffer);
  writeFileSync(audioPath, audioBuffer);

  let filters: string[] = [];

  if (options.fadeIn) {
    filters.push(`fade=in:0:${options.fadeIn * 30}`);
  }
  if (options.fadeOut) {
    filters.push(`fade=out:st=4:d=${options.fadeOut}`);
  }
  if (options.overlayText) {
    filters.push(
      `drawtext=text='${options.overlayText}':fontsize=24:fontcolor=white:x=(w-text_w)/2:y=h-50`
    );
  }

  const filterArg = filters.length > 0 ? `-vf "${filters.join(",")}"` : "";

  execSync(
    `ffmpeg -y -i "${videoPath}" -i "${audioPath}" ` +
    `-c:v libx264 -c:a aac -shortest ${filterArg} "${outputPath}"`,
    { stdio: "pipe" }
  );

  const fs = require("fs");
  return fs.readFileSync(outputPath);
}
```

### Image Post-Processing with Sharp

```typescript
import sharp from "sharp";

async function postProcessImage(
  imageBuffer: Buffer,
  operations: {
    resize?: { width: number; height: number; fit?: "cover" | "contain" | "fill" };
    watermark?: { text: string; opacity?: number };
    format?: "png" | "webp" | "avif" | "jpeg";
    quality?: number;
    blur?: number;
    sharpen?: boolean;
    tint?: string;         // hex color
  }
): Promise<Buffer> {
  let pipeline = sharp(imageBuffer);

  if (operations.resize) {
    pipeline = pipeline.resize(operations.resize);
  }

  if (operations.blur) {
    pipeline = pipeline.blur(operations.blur);
  }

  if (operations.sharpen) {
    pipeline = pipeline.sharpen();
  }

  if (operations.tint) {
    pipeline = pipeline.tint(operations.tint);
  }

  if (operations.watermark) {
    const { width = 1024, height = 1024 } = operations.resize ?? {};
    const svgWatermark = Buffer.from(`
      <svg width="${width}" height="${height}">
        <text x="50%" y="95%" text-anchor="middle"
              font-size="16" fill="white"
              opacity="${operations.watermark.opacity ?? 0.5}">
          ${operations.watermark.text}
        </text>
      </svg>
    `);
    pipeline = pipeline.composite([{ input: svgWatermark, blend: "over" }]);
  }

  const format = operations.format ?? "webp";
  const quality = operations.quality ?? 85;

  switch (format) {
    case "webp": return pipeline.webp({ quality }).toBuffer();
    case "avif": return pipeline.avif({ quality }).toBuffer();
    case "jpeg": return pipeline.jpeg({ quality }).toBuffer();
    case "png": return pipeline.png().toBuffer();
  }
}
```

## Composite Generation Pipelines

### Text → Image → Video → Music (Full Media Package)

```typescript
async function generateMediaPackage(
  concept: string,
  style: string
): Promise<{
  image: Buffer;
  video: Buffer;
  music: Buffer;
  composited: Buffer;
}> {
  // 1. Generate hero image
  const image = await generateImageFlux(
    buildImagePrompt({ subject: concept, style, mood: "cinematic", lighting: "dramatic" })
  );

  // 2. Generate video from image AND music in parallel
  const [video, music] = await Promise.all([
    animateImage(image, `${concept}, cinematic motion, ${style}`, "kling"),
    generateSoundEffect(`cinematic background music, ${style}, ambient`, 10),
  ]);

  // 3. Composite video + audio
  const composited = composeVideoWithAudio(video, music, {
    fadeIn: 0.5,
    fadeOut: 1.0,
    outputFormat: "mp4",
  });

  return { image, video, music, composited };
}
```

### AI-Narrated Slideshow from Text

```typescript
async function textToNarratedSlideshow(
  content: string,
  options: { voice?: string; musicStyle?: string } = {}
): Promise<Buffer> {
  const anthropic = new (await import("@anthropic-ai/sdk")).default();

  // 1. Break content into scenes with Claude
  const response = await anthropic.messages.create({
    model: "claude-sonnet-4-6",
    max_tokens: 4096,
    messages: [{
      role: "user",
      content: `Break this content into 5-8 visual scenes for a narrated slideshow.
      For each scene provide:
      - "image_prompt": detailed image generation prompt
      - "narration": what to say (2-3 sentences, conversational)

      Content: ${content}

      Return JSON array of scenes.`,
    }],
  });

  const scenes = JSON.parse(
    response.content[0].type === "text" ? response.content[0].text : "[]"
  );

  // 2. Generate all images and narrations in parallel
  const generated = await Promise.all(
    scenes.map(async (scene: { image_prompt: string; narration: string }) => {
      const [image, audio] = await Promise.all([
        generateImageFlux(scene.image_prompt),
        synthesizeVoice(scene.narration, { voiceId: options.voice }),
      ]);
      return { image, audio, narration: scene.narration };
    })
  );

  // 3. Compose into video with ffmpeg
  return composeSlideshow(generated, options.musicStyle);
}
```

## Storage & Delivery

```typescript
import { put } from "@vercel/blob";

async function storeGeneratedMedia(
  buffer: Buffer,
  filename: string,
  contentType: string
): Promise<string> {
  const blob = await put(filename, buffer, {
    access: "public",
    contentType,
    addRandomSuffix: true,
  });

  return blob.url;  // CDN URL ready to serve
}

// Usage:
// const url = await storeGeneratedMedia(imageBuffer, "hero.webp", "image/webp");
```

## Environment Variables

```bash
# Image Generation
OPENAI_API_KEY=sk-...
REPLICATE_API_TOKEN=r8_...

# Video Generation
RUNWAY_API_KEY=...

# Audio / Voice
ELEVENLABS_API_KEY=...

# Music
SUNO_API_KEY=...

# Storage
BLOB_READ_WRITE_TOKEN=...   # Vercel Blob

# Post-processing
FFMPEG_PATH=/usr/bin/ffmpeg  # Usually auto-detected
```

## Cost & Rate Limit Awareness

| Model | Cost (approx) | Time | Notes |
|-------|---------------|------|-------|
| DALL-E 3 HD | $0.08/image | 10-20s | Best instruction following |
| Flux Pro | $0.05/image | 5-10s | Best photorealism |
| SD 3.5 | $0.03/image | 5-15s | Best for ControlNet |
| Runway Gen-3 | $0.25/5s video | 30-120s | Best quality |
| Kling | $0.10/5s video | 30-60s | Best motion |
| ElevenLabs | $0.30/1000 chars | 1-3s | Best voice quality |
| Suno v4 | $0.10/song | 30-60s | Full song generation |

## Anti-Patterns

- **NEVER** generate without content moderation — check prompts AND outputs
- **NEVER** store generated media without metadata (prompt, model, timestamp, cost)
- **NEVER** serve raw model output — always post-process (format, compress, watermark)
- **NEVER** call generation APIs without rate limiting on your side
- **ALWAYS** provide fallback models (DALL-E fails → Flux → SD)
- **ALWAYS** cache identical prompts — don't regenerate the same content
- **ALWAYS** use async/background jobs for video and music generation (>30s)
- **ALWAYS** validate aspect ratios and dimensions before sending to APIs
- **ALWAYS** implement cost tracking per user/session to prevent abuse
