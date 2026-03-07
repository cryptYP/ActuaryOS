# NanoBanana Visual Analysis + Voice Interoperability

You are an expert in building multi-modal AI systems that combine visual analysis (NanoBanana 2 pattern), voice interfaces (LiveKit/Whisper/Deepgram), and real-time evidence processing. This skill covers scene reconstruction from partial data, enhancement pipelines, and voice-vision interop.

## NanoBanana 2 Architecture

### What NanoBanana Does
NanoBanana 2 is a visual analysis pipeline for:
1. **Scene reconstruction** from partial/incomplete photos
2. **Wound/print/mark enhancement** — digital forensic enhancement
3. **Scene diagram generation** — automated top-down diagrams from photos
4. **Measurement estimation** — dimensions from reference objects
5. **Pattern matching** — cross-reference visual patterns across cases

### System Architecture
```
┌─────────────────────────────────────────────────────────┐
│                   NanoBanana Pipeline                    │
├──────────┬──────────┬───────────┬──────────┬───────────┤
│  Ingest  │ Enhance  │ Analyze   │ Generate │  Output   │
│          │          │           │          │           │
│ Photos   │ Denoise  │ Object    │ Scene    │ Reports   │
│ Video    │ Sharpen  │ Detection │ Diagram  │ Diagrams  │
│ Scans    │ HDR      │ Measure   │ 3D Model │ Overlays  │
│ Voice    │ Contrast │ Classify  │ Timeline │ Audio     │
│ Notes    │ Super-   │ Pattern   │ Annotate │ Briefing  │
│          │ resolve  │ Match     │          │           │
└──────────┴──────────┴───────────┴──────────┴───────────┘
```

### Core Pipeline Implementation

```python
import cv2
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
from dataclasses import dataclass, field
from enum import Enum
import google.generativeai as genai

class EvidenceType(Enum):
    FOOTPRINT = "footprint"
    FINGERPRINT = "fingerprint"
    TIRE_TRACK = "tire_track"
    TOOL_MARK = "tool_mark"
    WOUND = "wound"
    SCENE_OVERVIEW = "scene_overview"
    DOCUMENT = "document"
    BLOOD_PATTERN = "blood_pattern"
    FIBER = "fiber"
    GENERAL = "general"

@dataclass
class AnalysisResult:
    evidence_type: EvidenceType
    description: str
    measurements: dict
    enhancements: list[str]  # Paths to enhanced images
    diagram: str | None       # SVG or ASCII diagram
    confidence: float
    metadata: dict = field(default_factory=dict)
    cross_references: list[dict] = field(default_factory=list)


class NanoBanana:
    """Visual analysis and scene reconstruction engine."""

    def __init__(self, gemini_api_key: str):
        genai.configure(api_key=gemini_api_key)
        self.vision_model = genai.GenerativeModel("gemini-2.5-pro")
        self.fast_model = genai.GenerativeModel("gemini-2.5-flash")

    # ─── IMAGE ENHANCEMENT PIPELINE ───────────────────────────────

    def enhance_evidence(self, image_path: str, evidence_type: EvidenceType) -> list[str]:
        """Apply type-specific enhancement pipeline. Returns paths to enhanced versions."""
        img = cv2.imread(image_path)
        enhanced_paths = []

        # Universal enhancements
        enhanced_paths.append(self._denoise(img, image_path))
        enhanced_paths.append(self._auto_levels(img, image_path))

        # Type-specific enhancements
        if evidence_type == EvidenceType.FOOTPRINT:
            enhanced_paths.extend(self._enhance_footprint(img, image_path))
        elif evidence_type == EvidenceType.FINGERPRINT:
            enhanced_paths.extend(self._enhance_fingerprint(img, image_path))
        elif evidence_type == EvidenceType.WOUND:
            enhanced_paths.extend(self._enhance_wound(img, image_path))
        elif evidence_type == EvidenceType.BLOOD_PATTERN:
            enhanced_paths.extend(self._enhance_blood_pattern(img, image_path))
        elif evidence_type == EvidenceType.TIRE_TRACK:
            enhanced_paths.extend(self._enhance_tracks(img, image_path))
        elif evidence_type == EvidenceType.DOCUMENT:
            enhanced_paths.extend(self._enhance_document(img, image_path))

        return enhanced_paths

    def _denoise(self, img: np.ndarray, path: str) -> str:
        """Non-local means denoising — preserves edges while removing noise."""
        denoised = cv2.fastNlMeansDenoisingColored(img, None, 10, 10, 7, 21)
        out_path = path.replace(".", "_denoised.")
        cv2.imwrite(out_path, denoised)
        return out_path

    def _auto_levels(self, img: np.ndarray, path: str) -> str:
        """CLAHE adaptive histogram equalization — reveals hidden detail."""
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        lab[:, :, 0] = clahe.apply(lab[:, :, 0])
        result = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
        out_path = path.replace(".", "_autolevels.")
        cv2.imwrite(out_path, result)
        return out_path

    def _enhance_footprint(self, img: np.ndarray, path: str) -> list[str]:
        """Footprint-specific: edge detection, depth mapping, pattern isolation."""
        results = []

        # Edge detection for tread pattern
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 50, 150)
        # Dilate edges for visibility
        kernel = np.ones((2, 2), np.uint8)
        edges = cv2.dilate(edges, kernel, iterations=1)
        edge_path = path.replace(".", "_edges.")
        cv2.imwrite(edge_path, edges)
        results.append(edge_path)

        # Emboss filter — simulates oblique lighting for depth
        kernel_emboss = np.array([[-2, -1, 0], [-1, 1, 1], [0, 1, 2]])
        embossed = cv2.filter2D(gray, -1, kernel_emboss)
        emboss_path = path.replace(".", "_emboss.")
        cv2.imwrite(emboss_path, embossed)
        results.append(emboss_path)

        # Frequency domain filtering — isolate tread pattern
        dft = cv2.dft(np.float32(gray), flags=cv2.DFT_COMPLEX_OUTPUT)
        dft_shift = np.fft.fftshift(dft)
        # High-pass filter to isolate fine patterns
        rows, cols = gray.shape
        crow, ccol = rows // 2, cols // 2
        mask = np.ones((rows, cols, 2), np.float32)
        r = 30  # Radius of low-frequency cutoff
        mask[crow-r:crow+r, ccol-r:ccol+r] = 0
        filtered = dft_shift * mask
        f_ishift = np.fft.ifftshift(filtered)
        result = cv2.idft(f_ishift)
        result = cv2.magnitude(result[:, :, 0], result[:, :, 1])
        result = cv2.normalize(result, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        freq_path = path.replace(".", "_freq.")
        cv2.imwrite(freq_path, result)
        results.append(freq_path)

        return results

    def _enhance_fingerprint(self, img: np.ndarray, path: str) -> list[str]:
        """Fingerprint enhancement: ridge enhancement, minutiae detection."""
        results = []
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # Gabor filter bank for ridge enhancement
        ksize = 31
        for theta in [0, np.pi/4, np.pi/2, 3*np.pi/4]:
            kern = cv2.getGaborKernel(
                (ksize, ksize), sigma=4.0, theta=theta,
                lambd=10.0, gamma=0.5, psi=0
            )
            filtered = cv2.filter2D(gray, cv2.CV_8UC3, kern)
            theta_deg = int(np.degrees(theta))
            gabor_path = path.replace(".", f"_gabor{theta_deg}.")
            cv2.imwrite(gabor_path, filtered)
            results.append(gabor_path)

        # Adaptive threshold for ridge/valley binarization
        binary = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, 11, 2
        )
        bin_path = path.replace(".", "_binary.")
        cv2.imwrite(bin_path, binary)
        results.append(bin_path)

        return results

    def _enhance_wound(self, img: np.ndarray, path: str) -> list[str]:
        """Wound analysis: color isolation, measurement overlay, depth estimation."""
        results = []

        # Isolate red/bruise channels
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        # Red/wound tones
        lower_red1 = np.array([0, 50, 50])
        upper_red1 = np.array([10, 255, 255])
        lower_red2 = np.array([160, 50, 50])
        upper_red2 = np.array([180, 255, 255])
        mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
        mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
        wound_mask = mask1 | mask2
        wound_isolated = cv2.bitwise_and(img, img, mask=wound_mask)
        wound_path = path.replace(".", "_wound_isolated.")
        cv2.imwrite(wound_path, wound_isolated)
        results.append(wound_path)

        # Bruise/purple tones (healing indicators)
        lower_purple = np.array([120, 30, 30])
        upper_purple = np.array([160, 255, 255])
        bruise_mask = cv2.inRange(hsv, lower_purple, upper_purple)
        bruise_isolated = cv2.bitwise_and(img, img, mask=bruise_mask)
        bruise_path = path.replace(".", "_bruise.")
        cv2.imwrite(bruise_path, bruise_isolated)
        results.append(bruise_path)

        return results

    def _enhance_blood_pattern(self, img: np.ndarray, path: str) -> list[str]:
        """Blood pattern analysis: spatter isolation, directionality."""
        results = []
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

        # Isolate blood-colored regions
        lower = np.array([0, 80, 30])
        upper = np.array([15, 255, 200])
        mask = cv2.inRange(hsv, lower, upper)

        # Clean up mask
        kernel = np.ones((3, 3), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)

        # Find contours for individual drops
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        annotated = img.copy()
        for cnt in contours:
            if cv2.contourArea(cnt) > 20:  # Filter noise
                # Fit ellipse to determine directionality
                if len(cnt) >= 5:
                    ellipse = cv2.fitEllipse(cnt)
                    cv2.ellipse(annotated, ellipse, (0, 255, 0), 1)

                    # Draw directionality arrow
                    center = (int(ellipse[0][0]), int(ellipse[0][1]))
                    angle = np.radians(ellipse[2])
                    end = (int(center[0] + 20*np.cos(angle)),
                           int(center[1] + 20*np.sin(angle)))
                    cv2.arrowedLine(annotated, center, end, (0, 255, 255), 1)

        annotated_path = path.replace(".", "_blood_analysis.")
        cv2.imwrite(annotated_path, annotated)
        results.append(annotated_path)

        return results

    def _enhance_tracks(self, img: np.ndarray, path: str) -> list[str]:
        """Tire/shoe track: straighten, isolate tread, measure."""
        results = []
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # Morphological gradient to highlight track edges
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        gradient = cv2.morphologyEx(gray, cv2.MORPH_GRADIENT, kernel)
        grad_path = path.replace(".", "_gradient.")
        cv2.imwrite(grad_path, gradient)
        results.append(grad_path)

        # Hough lines for track direction detection
        edges = cv2.Canny(gray, 50, 150)
        lines = cv2.HoughLinesP(edges, 1, np.pi/180, 50, minLineLength=50, maxLineGap=10)
        line_img = img.copy()
        if lines is not None:
            for line in lines:
                x1, y1, x2, y2 = line[0]
                cv2.line(line_img, (x1, y1), (x2, y2), (0, 255, 0), 2)
        line_path = path.replace(".", "_tracklines.")
        cv2.imwrite(line_path, line_img)
        results.append(line_path)

        return results

    def _enhance_document(self, img: np.ndarray, path: str) -> list[str]:
        """Document: deskew, binarize, OCR-prep."""
        results = []
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # Adaptive binarization for text clarity
        binary = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                        cv2.THRESH_BINARY, 21, 10)
        bin_path = path.replace(".", "_docbin.")
        cv2.imwrite(bin_path, binary)
        results.append(bin_path)

        # Deskew
        coords = np.column_stack(np.where(binary > 0))
        if len(coords) > 5:
            angle = cv2.minAreaRect(coords)[-1]
            if angle < -45:
                angle = -(90 + angle)
            else:
                angle = -angle
            h, w = gray.shape
            center = (w // 2, h // 2)
            M = cv2.getRotationMatrix2D(center, angle, 1.0)
            deskewed = cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_CUBIC,
                                       borderMode=cv2.BORDER_REPLICATE)
            deskew_path = path.replace(".", "_deskewed.")
            cv2.imwrite(deskew_path, deskewed)
            results.append(deskew_path)

        return results

    # ─── SCENE RECONSTRUCTION ─────────────────────────────────────

    async def reconstruct_scene(
        self,
        photos: list[str],
        notes: list[str] | None = None,
        voice_transcripts: list[str] | None = None,
    ) -> dict:
        """
        Build comprehensive scene understanding from partial photos + notes + voice.
        This is the core NanoBanana 2 scene reconstruction.
        """
        prompt_parts = [
            """You are NanoBanana 2, a forensic scene reconstruction AI.
            Given partial photos, written notes, and voice transcripts from investigators,
            reconstruct the complete scene. Generate:

            1. SCENE DESCRIPTION: Detailed narrative of the scene
            2. SPATIAL LAYOUT: ASCII top-down diagram with labeled positions
            3. EVIDENCE MAP: Location of each piece of evidence in the diagram
            4. PHOTO ALIGNMENT: How each photo relates to the overall scene
            5. MEASUREMENTS: Estimated dimensions using reference objects
            6. GAPS: What areas/angles are NOT covered by photos
            7. RECOMMENDED SHOTS: Additional photos needed for completeness
            8. TIMELINE INDICATORS: Any temporal evidence (shadows, decomp, etc.)

            Be precise. Use compass directions. Measure in feet/inches.\n\n"""
        ]

        for i, photo_path in enumerate(photos):
            prompt_parts.append(f"\n[PHOTO {i+1}]")
            prompt_parts.append(Image.open(photo_path))

        if notes:
            for i, note in enumerate(notes):
                prompt_parts.append(f"\n[INVESTIGATOR NOTE {i+1}]\n{note}")

        if voice_transcripts:
            for i, transcript in enumerate(voice_transcripts):
                prompt_parts.append(f"\n[VOICE TRANSCRIPT {i+1}]\n{transcript}")

        prompt_parts.append("""
        Return JSON:
        {
            "scene_description": "...",
            "layout_diagram": "ASCII art with N/S/E/W orientation",
            "evidence_items": [
                {"id": "E1", "type": "...", "location": "...", "description": "..."}
            ],
            "photo_alignment": [
                {"photo": 1, "position": "...", "facing": "...", "covers": "..."}
            ],
            "measurements": [
                {"item": "...", "dimension": "...", "reference_used": "...", "confidence": 0.8}
            ],
            "coverage_gaps": ["..."],
            "recommended_photos": ["..."],
            "timeline_indicators": ["..."]
        }
        """)

        response = self.vision_model.generate_content(prompt_parts)
        return json.loads(response.text)

    # ─── SCENE DIAGRAM GENERATION ─────────────────────────────────

    async def generate_diagram(self, scene_data: dict) -> str:
        """Generate SVG scene diagram from reconstruction data."""
        response = self.vision_model.generate_content(f"""
        Generate an SVG scene diagram based on this reconstruction data.
        Use simple shapes: rectangles for furniture/structures, circles for evidence markers,
        lines for walls/boundaries, arrows for movement/direction.

        Include a compass rose, scale bar, and legend.

        Colors:
        - Red markers: primary evidence
        - Blue markers: secondary evidence
        - Green: entry/exit points
        - Gray: structures/furniture
        - Yellow dashed: areas not photographed

        Scene data: {json.dumps(scene_data)}

        Return ONLY valid SVG markup.
        """)
        return response.text

    # ─── MEASUREMENT FROM REFERENCE ───────────────────────────────

    def measure_from_reference(
        self,
        image_path: str,
        reference_object: str,
        reference_size_mm: float,
        target_points: list[tuple[int, int]],  # [(x1,y1), (x2,y2)]
    ) -> dict:
        """Calculate real-world measurements using a reference object in frame."""
        img = cv2.imread(image_path)

        # Detect reference object using template matching or ArUco markers
        # For ArUco markers (most precise):
        aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        detector = cv2.aruco.ArucoDetector(aruco_dict)
        corners, ids, _ = detector.detectMarkers(img)

        if ids is not None and len(corners) > 0:
            # Calculate pixels per mm from ArUco marker
            marker_corners = corners[0][0]
            side_pixels = np.linalg.norm(marker_corners[0] - marker_corners[1])
            marker_size_mm = reference_size_mm
            px_per_mm = side_pixels / marker_size_mm
        else:
            # Manual reference: user specifies reference size
            px_per_mm = None  # Will need manual input

        if px_per_mm and len(target_points) >= 2:
            pixel_distance = np.linalg.norm(
                np.array(target_points[0]) - np.array(target_points[1])
            )
            real_distance_mm = pixel_distance / px_per_mm

            return {
                "distance_mm": round(real_distance_mm, 1),
                "distance_inches": round(real_distance_mm / 25.4, 2),
                "distance_cm": round(real_distance_mm / 10, 2),
                "pixels_per_mm": round(px_per_mm, 2),
                "confidence": "high" if ids is not None else "medium",
                "reference_used": reference_object,
            }

        return {"error": "Could not establish scale", "confidence": "low"}
```

## Voice-Vision Interoperability

### Architecture
```
┌───────────────┐     ┌──────────────────┐     ┌────────────────┐
│ Investigator  │     │  Voice Pipeline   │     │ Vision Pipeline│
│ (in field)    │     │                   │     │                │
│ Speaks +      │────>│ STT (Deepgram)    │     │ NanoBanana     │
│ Points camera │     │  ↓                │     │ Enhancement    │
│               │     │ Intent Detection  │────>│ Analysis       │
│               │     │  ↓                │     │ Reconstruction │
│               │     │ Gemini Reasoning  │<────│                │
│               │     │  ↓                │     └────────────────┘
│               │<────│ TTS Response      │
└───────────────┘     └──────────────────┘
```

### Voice Commands That Trigger Vision Analysis
```python
class VoiceVisionBridge:
    """Connects voice input to visual analysis pipeline."""

    def __init__(self, nanobanana: NanoBanana):
        self.nb = nanobanana
        self.current_frame = None  # From camera feed
        self.session_evidence = []  # Accumulated during session

        # Intent patterns — what voice commands trigger what vision actions
        self.intents = {
            "capture": {
                "triggers": ["take a photo", "capture this", "snap this", "photograph",
                             "document this", "record this"],
                "action": self.capture_and_analyze,
            },
            "measure": {
                "triggers": ["measure", "how big", "how wide", "how long", "dimensions",
                             "what size", "distance between"],
                "action": self.measure_current_view,
            },
            "enhance": {
                "triggers": ["enhance", "zoom in", "clarify", "sharpen", "make clearer",
                             "can you see", "hard to see"],
                "action": self.enhance_current_view,
            },
            "identify": {
                "triggers": ["what is this", "identify", "what am I looking at",
                             "what type", "classify this"],
                "action": self.identify_evidence,
            },
            "compare": {
                "triggers": ["compare", "match", "similar to", "seen before",
                             "looks like", "same as"],
                "action": self.cross_reference,
            },
            "diagram": {
                "triggers": ["create diagram", "map this out", "scene layout",
                             "draw the scene", "diagram"],
                "action": self.generate_scene_diagram,
            },
            "note": {
                "triggers": ["note that", "record observation", "log this",
                             "important detail", "make a note"],
                "action": self.log_observation,
            },
            "brief": {
                "triggers": ["brief me", "summary", "what do we have",
                             "case status", "recap", "debrief"],
                "action": self.generate_briefing,
            },
        }

    async def process_voice_input(self, transcript: str, frame: np.ndarray | None = None):
        """Route voice command to appropriate vision action."""
        if frame is not None:
            self.current_frame = frame

        # Detect intent
        transcript_lower = transcript.lower()
        for intent_name, config in self.intents.items():
            if any(trigger in transcript_lower for trigger in config["triggers"]):
                result = await config["action"](transcript, self.current_frame)
                return {
                    "intent": intent_name,
                    "result": result,
                    "spoken_response": self.format_for_speech(intent_name, result),
                }

        # No specific intent — log as general observation
        return await self.log_observation(transcript, self.current_frame)

    async def capture_and_analyze(self, transcript: str, frame: np.ndarray) -> dict:
        """Capture current frame, enhance, and analyze."""
        # Save frame
        timestamp = int(time.time())
        path = f"captures/evidence_{timestamp}.jpg"
        cv2.imwrite(path, frame)

        # Auto-detect evidence type via Gemini
        evidence_type = await self.nb.classify_evidence(path)

        # Run enhancement pipeline
        enhanced = self.nb.enhance_evidence(path, evidence_type)

        # AI analysis
        analysis = await self.nb.analyze_with_gemini(path, enhanced, transcript)

        self.session_evidence.append({
            "path": path,
            "enhanced": enhanced,
            "type": evidence_type,
            "analysis": analysis,
            "voice_context": transcript,
            "timestamp": timestamp,
        })

        return analysis

    async def measure_current_view(self, transcript: str, frame: np.ndarray) -> dict:
        """Measure objects in current camera view."""
        path = f"captures/measure_{int(time.time())}.jpg"
        cv2.imwrite(path, frame)

        # Try ArUco marker detection first
        measurements = self.nb.measure_from_reference(
            path, "aruco_marker", 50.0, []  # Points will be auto-detected
        )

        # Supplement with AI estimation
        ai_measurements = await self.nb.vision_model.generate_content([
            "Estimate measurements of all visible objects. Use any reference "
            "objects (coins, pens, rulers, hands) for scale. Return JSON with "
            "measurements in both metric and imperial.",
            Image.open(path)
        ])

        return {
            "precise": measurements,
            "estimated": json.loads(ai_measurements.text),
        }

    async def cross_reference(self, transcript: str, frame: np.ndarray) -> dict:
        """Compare current view against case database (ChromaDB)."""
        path = f"captures/compare_{int(time.time())}.jpg"
        cv2.imwrite(path, frame)

        # Get description from vision model
        description = await self.nb.describe_evidence(path)

        # Search ChromaDB for similar evidence
        from chromadb_client import evidence_collection
        similar = evidence_collection.query(
            query_texts=[description],
            n_results=5,
            where={"type": {"$eq": await self.nb.classify_evidence(path)}},
        )

        return {
            "current_description": description,
            "matches": [
                {
                    "case_id": meta["case_id"],
                    "similarity": 1 - dist,
                    "description": doc,
                    "date": meta.get("date"),
                    "location": meta.get("location"),
                }
                for doc, meta, dist in zip(
                    similar["documents"][0],
                    similar["metadatas"][0],
                    similar["distances"][0]
                )
                if dist < 0.4  # Only high-confidence matches
            ]
        }

    def format_for_speech(self, intent: str, result: dict) -> str:
        """Format analysis result for text-to-speech output."""
        if intent == "capture":
            return (
                f"Evidence captured and analyzed. "
                f"Classified as {result.get('type', 'unknown')}. "
                f"{result.get('summary', 'Analysis complete.')}"
            )
        elif intent == "measure":
            est = result.get("estimated", {})
            return f"Measurement estimate: {est.get('primary', 'unable to determine')}."
        elif intent == "compare":
            matches = result.get("matches", [])
            if matches:
                best = matches[0]
                return (
                    f"Found a match. {int(best['similarity']*100)}% similar to "
                    f"evidence from case {best['case_id']}, "
                    f"dated {best.get('date', 'unknown')}, "
                    f"location {best.get('location', 'unknown')}."
                )
            return "No similar evidence found in the database."
        elif intent == "brief":
            count = len(self.session_evidence)
            return f"Session summary: {count} evidence items captured and analyzed so far."
        return "Done."
```

## LiveKit Voice Agent Integration

```python
from livekit.agents import AgentSession, Agent

class NanoBananaVoiceAgent(Agent):
    """Field agent that combines voice commands with visual analysis."""

    def __init__(self):
        super().__init__(
            instructions="""You are NanoBanana, a forensic visual analysis assistant.
            You help investigators in the field by:
            - Analyzing evidence photos when they point their camera
            - Measuring objects using reference markers
            - Enhancing images to reveal hidden details
            - Cross-referencing patterns against the case database
            - Generating scene diagrams from photos
            - Creating audio briefings

            Keep responses SHORT and CLEAR — investigators are working hands-free.
            Use specific measurements and directions (north, south, 3 feet, etc.).""",
        )
        self.bridge = VoiceVisionBridge(NanoBanana(os.environ["GEMINI_API_KEY"]))

    async def on_user_speech(self, text: str, session: AgentSession):
        # Get current camera frame if available
        frame = await self.get_latest_video_frame(session)

        result = await self.bridge.process_voice_input(text, frame)

        # Speak the response
        await session.say(result["spoken_response"])

        # If visual result generated, send to investigator's display
        if "diagram" in result.get("result", {}):
            await self.send_visual(session, result["result"]["diagram"])
```

## Deployment on Vercel

### API Routes for NanoBanana
```tsx
// src/app/api/analyze/route.ts
export const runtime = "nodejs";  // Need OpenCV bindings — can't use Edge
export const maxDuration = 60;    // Allow longer processing

export async function POST(req: Request) {
  const formData = await req.formData();
  const image = formData.get("image") as File;
  const evidenceType = formData.get("type") as string;
  const voiceContext = formData.get("voice_context") as string;

  // Process with NanoBanana pipeline
  // ...
}
```

## Anti-Patterns to Avoid
- **NEVER** auto-delete or modify original evidence images — only create copies
- **NEVER** present AI analysis as conclusive — always flag confidence levels
- **NEVER** store unencrypted evidence data — encrypt at rest
- **NEVER** skip chain-of-custody logging for digital evidence
- **NEVER** rely solely on AI measurements — always verify with physical tools
- **ALWAYS** keep original metadata (EXIF) intact on evidence photos
- **ALWAYS** log every AI operation for audit trail
