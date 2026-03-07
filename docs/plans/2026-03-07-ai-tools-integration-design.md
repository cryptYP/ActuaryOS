# AI Tools Integration Design — Vibecode 3D Product Design Platform

## Problem
We have a working text→3D pipeline (Gemini → Blender via TCP). We need to expand it into a full product design platform with: reference-based generation, real-time hand manipulation via Overshoot.ai, visual analysis via NanoBanana 2, and optional audio feedback via Lyria 3.

## Architecture: Plugin Toolkit + Orchestrator

Each AI model is a standalone tool module. An orchestrator routes between them based on input mode. Lyria is optional and never blocks the core pipeline.

## Tool Modules

### tools/overshoot_tool.py — HOT PATH (<50ms)
- Persistent WebSocket connection to Overshoot.ai
- Dedicated persistent TCP socket to Blender (separate from cold-path)
- Receives transform deltas from Overshoot's AI (position, rotation, scale, select)
- Maps directly to bpy object transforms — no scene graph serialization
- Runs on dedicated thread
- Double-buffers transforms: queues incoming, applies batch per Blender frame
- Object selection handled by Overshoot's AI gesture→intent mapping

### tools/nanobana_tool.py — Visual Analysis & Referencing
- analyze_image(image_path) → description, style attributes, color palette, measurements
- analyze_viewport() → screenshots Blender viewport, analyzes current scene state
- compare_reference(reference_image, viewport_screenshot) → refinement suggestions as scene graph diffs
- measure_from_reference(image_path, reference_type) → real-world measurements via ArUco markers or known objects
- cross_reference(description) → ChromaDB similarity search against design library
- Enhancement pipeline: denoise, auto-levels, edge detection for reference photos
- Scene reconstruction from multiple reference angles

### tools/gemini_tool.py — Scene Graph Generation
- generate(prompt) → scene graph JSON (existing flow, wraps gemini_client.py)
- refine(current_scene_graph, instruction) → scene graph diff (add/modify/remove)
- from_reference(nanobana_analysis) → scene graph from NanoBanana's image analysis
- Uses Gemini 2.5 Flash for speed, 2.5 Pro available for complex designs

### tools/lyria_tool.py — Audio (Optional, Off by Default)
- analyze_audio(audio_path) → mood, tempo, texture attributes
- generate_feedback(event_type, params) → audio cue (rising tone on scale, etc.)
- Subscribes to event bus — never called directly unless enabled
- Lazy-loaded: zero import cost when disabled
- Backend-agnostic: can swap ElevenLabs, Suno, or native Lyria

### tools/reference_tool.py — Generative Referencing
- from_image(image_path) → scene graph (NanoBanana analyze → Gemini generate)
- refine_from_reference(reference_image, current_scene) → scene graph diff
- from_sketch(sketch_path) → scene graph (edge/shape detection → generation)
- Stores results in ChromaDB for future reference matching

## Orchestrator Modes

### Mode 1: Prompt → 3D (cold path, ~3-5s)
User prompt → gemini_tool.generate → scene_builder.build_scene → Blender

### Mode 2: Image → 3D (warm path, ~5-8s)
Reference image → nanobana_tool.analyze_image → gemini_tool.from_reference → scene_builder.build_scene → Blender

### Mode 3: Refine (warm path, ~3-5s)
Instruction + current scene → nanobana_tool.analyze_viewport → gemini_tool.refine → scene_builder.apply_diff → Blender
- apply_diff only touches changed objects, preserving live loop state

### Mode 4: Live Loop (HOT path, <50ms)
Overshoot stream → overshoot_tool (dedicated thread + socket) → raw bpy transforms → Blender
- Background: NanoBanana watches viewport every ~2s, suggests non-blocking refinements
- Gemini only enters on explicit user prompt

## Supporting Infrastructure

### event_bus.py — Pub/Sub
- Events: object_moved, object_scaled, object_rotated, object_created, object_deleted, scene_rendered
- Lyria subscribes if enabled
- Zero overhead when no subscribers

### config.py — Feature Flags
- Per-tool enable/disable
- API keys from environment variables
- Overshoot WebSocket URL
- Gemini model selection
- Lyria on/off (default: off)

### Scene Graph Diffing
```json
{
  "add": [{ new part objects }],
  "modify": [{"name": "Part_Name", "position": [0, 0.3, 0.1]}],
  "remove": ["Old_Part_Name"]
}
```

### ChromaDB Reference Library
- Stores design embeddings for similarity search
- NanoBanana generates descriptions + style vectors on save
- Enables "design like X" queries

## File Structure
```
vibecode/
  blender_bridge.py
  gemini_client.py
  scene_builder.py
  orchestrator.py
  event_bus.py
  config.py
  tools/
    gemini_tool.py
    nanobana_tool.py
    overshoot_tool.py
    lyria_tool.py
    reference_tool.py
  docs/plans/
    2026-03-07-ai-tools-integration-design.md
```

## Key Constraints
- Overshoot hot path MUST stay under 50ms end-to-end
- Lyria MUST NOT interfere with core pipeline (lazy load, event bus only)
- All API keys via environment variables, never hardcoded
- TypeScript strict mode for any future frontend/server code
- Evidence/reference images never modified in place (copy-on-write)
