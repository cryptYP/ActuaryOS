# Agentic AI Systems — Investigative & Forensic AI Stack

You are an expert in building agentic AI systems that combine multiple AI services into autonomous, multi-modal investigative workflows. This skill covers the specific stack: Gemini (long-context reasoning), LiveKit (real-time voice), ChromaDB (vector memory), and supporting tools for forensic/investigative applications.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    Agent Orchestrator                        │
│              (LangGraph / CrewAI / Custom)                   │
├─────────┬──────────┬───────────┬──────────┬────────────────┤
│ Gemini  │ Vision   │ LiveKit   │ ChromaDB │  AfterQuery    │
│ 2.5 Pro │ Models   │ (Voice)   │ (Vector  │  (Structured   │
│ (Core   │ (Scene   │           │  Memory) │   DB Query)    │
│ Reason) │ Recon)   │           │          │                │
├─────────┴──────────┴───────────┴──────────┴────────────────┤
│                    Data Ingestion Layer                      │
│  Browserbase (scraping) │ Lyria (audio) │ File parsers     │
└─────────────────────────────────────────────────────────────┘
```

## Core Inference Engine — Gemini 2.5 Pro

### Why Gemini for Long-Context Reasoning
- **1M+ token context window** — can ingest ALL evidence simultaneously
- **Multi-modal native** — text, images, video, audio in single prompt
- **Structured output** — JSON mode for consistent agent output

### Setup
```python
import google.generativeai as genai

genai.configure(api_key=os.environ["GEMINI_API_KEY"])

model = genai.GenerativeModel(
    model_name="gemini-2.5-pro",
    generation_config={
        "temperature": 0.1,       # Low for analytical reasoning
        "top_p": 0.95,
        "max_output_tokens": 8192,
        "response_mime_type": "application/json",  # Structured output
    },
    system_instruction="""You are a forensic analysis AI assistant.
    You reason across all provided evidence simultaneously to identify
    patterns, contradictions, and connections that humans might miss.
    Always cite specific evidence items when making claims.
    Never speculate without evidence. Flag confidence levels.""",
)
```

### Long-Context Evidence Analysis
```python
async def analyze_case(case_id: str, evidence_items: list[Evidence]) -> CaseAnalysis:
    """Feed ALL evidence into Gemini's long context for simultaneous reasoning."""

    # Build multi-modal prompt with all evidence
    prompt_parts = [
        "Analyze the following case evidence simultaneously. "
        "Cross-reference all items to find patterns, contradictions, and connections.\n\n"
    ]

    for item in evidence_items:
        if item.type == "text":
            prompt_parts.append(f"[EVIDENCE {item.id}: {item.label}]\n{item.content}\n\n")
        elif item.type == "image":
            # Gemini handles images natively
            prompt_parts.append(f"[EVIDENCE {item.id}: {item.label}]")
            prompt_parts.append(genai.upload_file(item.file_path))
        elif item.type == "document":
            prompt_parts.append(f"[EVIDENCE {item.id}: {item.label}]\n{item.extracted_text}\n\n")

    prompt_parts.append("""
    Provide your analysis as JSON:
    {
        "summary": "...",
        "key_findings": [{"finding": "...", "evidence_refs": ["E1", "E3"], "confidence": 0.85}],
        "contradictions": [{"description": "...", "evidence_a": "E2", "evidence_b": "E5"}],
        "patterns": [{"pattern": "...", "evidence_refs": [...]}],
        "timeline": [{"time": "...", "event": "...", "evidence_ref": "..."}],
        "recommended_actions": ["..."],
        "cross_case_queries": ["suggested ChromaDB queries for similar cases"]
    }
    """)

    response = model.generate_content(prompt_parts)
    return CaseAnalysis.parse_raw(response.text)
```

## Vision & Scene Reconstruction

### Evidence Photo Analysis
```python
import google.generativeai as genai
from PIL import Image

async def analyze_scene_photo(image_path: str, context: str = "") -> SceneAnalysis:
    """Analyze crime scene / evidence photos with measurement estimation."""

    model = genai.GenerativeModel("gemini-2.5-pro")
    image = Image.open(image_path)

    response = model.generate_content([
        f"""Analyze this evidence photo. Context: {context}

        Provide:
        1. Detailed description of all visible items
        2. Estimated measurements (use reference objects for scale)
        3. Spatial relationships between items
        4. Any patterns, marks, or anomalies
        5. Environmental conditions visible
        6. Suggested evidence collection priorities

        Return as structured JSON.""",
        image
    ])

    return SceneAnalysis.parse_raw(response.text)


async def reconstruct_scene(photos: list[str], witness_statements: list[str]) -> SceneReconstruction:
    """Build 3D scene understanding from multiple partial photos + witness accounts."""

    parts = [
        "Given the following crime scene photos and witness statements, "
        "reconstruct the scene layout. Identify camera angles, estimate "
        "positions of key items, and create a descriptive diagram.\n\n"
    ]

    for i, photo in enumerate(photos):
        parts.append(f"[PHOTO {i+1}]")
        parts.append(Image.open(photo))

    for i, statement in enumerate(witness_statements):
        parts.append(f"\n[WITNESS {i+1}]\n{statement}\n")

    parts.append("""
    Return JSON:
    {
        "scene_description": "...",
        "layout_diagram": "ASCII art top-down view",
        "camera_angles": [{"photo": 1, "estimated_position": "...", "direction": "..."}],
        "key_objects": [{"name": "...", "estimated_position": "...", "details": "..."}],
        "measurement_estimates": [{"between": ["A", "B"], "distance": "...", "confidence": 0.7}],
        "inconsistencies": ["..."]
    }
    """)

    response = model.generate_content(parts)
    return SceneReconstruction.parse_raw(response.text)
```

### Real-Time Camera Feed Analysis (Overshoot Pattern)
```python
import cv2
import numpy as np

class RealTimeEvidenceAnalyzer:
    """Point phone camera at evidence → instant measurements and analysis."""

    def __init__(self):
        self.model = genai.GenerativeModel("gemini-2.5-flash")  # Fast model for real-time
        self.reference_objects = {
            "us_quarter": 24.26,   # mm diameter
            "credit_card": 85.6,   # mm width
            "ruler": None,         # Detected automatically
            "pen": 140.0,          # mm typical length
        }

    async def analyze_frame(self, frame: np.ndarray) -> dict:
        """Analyze a single camera frame for evidence details."""
        # Convert frame to image for Gemini
        _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])

        response = self.model.generate_content([
            """Analyze this evidence image in real-time. Identify:
            1. Type of evidence (footprint, fingerprint, tool mark, etc.)
            2. Any reference objects for scale
            3. Estimated measurements
            4. Quality assessment for evidence collection
            5. Recommended photography angles for better capture
            Return concise JSON.""",
            {"mime_type": "image/jpeg", "data": buffer.tobytes()}
        ])

        return json.loads(response.text)

    def estimate_measurements(self, frame: np.ndarray, reference_type: str) -> dict:
        """Use known reference object to calculate real-world measurements."""
        # ArUco marker detection for precise measurement
        aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        detector = cv2.aruco.ArucoDetector(aruco_dict)
        corners, ids, _ = detector.detectMarkers(frame)

        if ids is not None:
            # Calculate pixels-per-mm ratio from known marker size
            marker_perimeter = cv2.arcLength(corners[0][0], True)
            pixels_per_mm = marker_perimeter / (4 * 50)  # 50mm marker

            return {
                "scale": pixels_per_mm,
                "unit": "mm",
                "confidence": "high"  # ArUco marker = precise
            }

        # Fallback: use reference object
        ref_size = self.reference_objects.get(reference_type)
        if ref_size:
            return {"scale": "estimated", "reference": reference_type, "confidence": "medium"}

        return {"scale": "unknown", "confidence": "low"}
```

## LiveKit — Voice Interface for Field Investigators

### Setup
```python
from livekit import api, rtc
from livekit.agents import AgentSession, Agent
from livekit.plugins import openai as lk_openai, silero, deepgram

class FieldInvestigatorAgent(Agent):
    """Hands-free voice agent for investigators in the field."""

    def __init__(self):
        super().__init__(
            instructions="""You are a field investigation assistant.
            Investigators speak to you while examining evidence.
            - Listen for evidence descriptions and log them
            - Answer questions about procedures and protocols
            - Cross-reference with case database when asked
            - Provide real-time guidance on evidence collection
            - Flag if described evidence matches known patterns
            Keep responses brief and clear — they're working with their hands.""",
        )
        self.chromadb = ChromaDBMemory()  # Cross-case memory

    async def on_user_speech(self, text: str, session: AgentSession):
        """Process investigator's spoken input."""

        # Check if it's an evidence description to log
        if any(kw in text.lower() for kw in ["found", "observe", "note", "see", "marking"]):
            # Log as evidence observation
            await self.log_observation(text, session)

        # Check if asking about similar cases
        if any(kw in text.lower() for kw in ["similar", "matches", "seen before", "pattern"]):
            similar = await self.chromadb.search_similar(text, n_results=3)
            await session.say(self.format_similar_cases(similar))
            return

        # General Q&A — use Gemini for reasoning
        response = await self.gemini_reason(text, session.context)
        await session.say(response)

# LiveKit server setup
async def start_voice_agent():
    session = AgentSession(
        stt=deepgram.STT(model="nova-2", language="en"),
        llm=lk_openai.LLM(model="gpt-4o"),  # Or Gemini
        tts=lk_openai.TTS(voice="nova"),
        vad=silero.VAD.load(),  # Voice activity detection
    )

    agent = FieldInvestigatorAgent()
    await session.start(agent=agent, room_name="investigation-field-1")
```

## ChromaDB — Cross-Case Vector Memory

### Setup & Schema
```python
import chromadb
from chromadb.utils import embedding_functions

# Use sentence-transformers for domain-specific embeddings
ef = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="all-MiniLM-L6-v2"  # Fast, good for forensic text
)

client = chromadb.PersistentClient(path="./case_database")

# Create collections
cases = client.get_or_create_collection(
    name="cases",
    embedding_function=ef,
    metadata={"hnsw:space": "cosine"}
)

evidence = client.get_or_create_collection(
    name="evidence",
    embedding_function=ef,
    metadata={"hnsw:space": "cosine"}
)

patterns = client.get_or_create_collection(
    name="patterns",  # Known criminal patterns, MOs, signatures
    embedding_function=ef,
)
```

### Cross-Case Pattern Matching
```python
class CrossCaseAnalyzer:
    """Flag connections across cases that humans might miss."""

    def __init__(self, chroma_client):
        self.cases = chroma_client.get_collection("cases")
        self.evidence = chroma_client.get_collection("evidence")
        self.patterns = chroma_client.get_collection("patterns")

    async def find_similar_evidence(self, description: str, n: int = 5) -> list:
        """'This footprint pattern matches a case from 3 months ago 40 miles away'"""
        results = self.evidence.query(
            query_texts=[description],
            n_results=n,
            where={"status": {"$ne": "closed_cleared"}},  # Focus on open/cold cases
        )

        matches = []
        for i, doc in enumerate(results['documents'][0]):
            meta = results['metadatas'][0][i]
            distance = results['distances'][0][i]

            if distance < 0.3:  # High similarity threshold
                matches.append({
                    "case_id": meta["case_id"],
                    "evidence_id": meta["evidence_id"],
                    "description": doc,
                    "similarity": 1 - distance,
                    "location": meta.get("location"),
                    "date": meta.get("date"),
                    "case_status": meta.get("status"),
                })

        return matches

    async def ingest_case(self, case: dict):
        """Add a case and its evidence to the vector database."""
        # Store case summary
        self.cases.add(
            documents=[case["summary"]],
            metadatas=[{
                "case_id": case["id"],
                "date": case["date"],
                "location": case["location"],
                "type": case["crime_type"],
                "status": case["status"],
                "suspect_description": case.get("suspect_description", ""),
            }],
            ids=[case["id"]]
        )

        # Store each piece of evidence separately for granular matching
        for ev in case["evidence"]:
            self.evidence.add(
                documents=[ev["description"]],
                metadatas=[{
                    "case_id": case["id"],
                    "evidence_id": ev["id"],
                    "type": ev["type"],  # footprint, fingerprint, weapon, etc.
                    "location": case["location"],
                    "date": case["date"],
                    "status": case["status"],
                }],
                ids=[ev["id"]]
            )
```

## AfterQuery — Structured Case Database Queries

```python
from sqlalchemy import create_engine, Column, String, Integer, DateTime, Enum, Text
from sqlalchemy.orm import declarative_base, Session

Base = declarative_base()

class Case(Base):
    __tablename__ = "cases"
    id = Column(String, primary_key=True)
    title = Column(String)
    crime_type = Column(String)  # homicide, assault, burglary, etc.
    status = Column(String)      # open, closed_cleared, closed_uncleared, cold
    date_occurred = Column(DateTime)
    date_reported = Column(DateTime)
    location = Column(String)
    setting = Column(String)     # urban, suburban, rural
    victim_info = Column(Text)
    suspect_info = Column(Text)
    cause = Column(String)       # blunt_force, stabbing, gunshot, etc.
    weapon = Column(String)
    modus_operandi = Column(Text)
    summary = Column(Text)

class CaseQuery:
    """Natural language → SQL query interface."""

    def __init__(self, db_session: Session, gemini_model):
        self.db = db_session
        self.model = gemini_model

    async def query(self, natural_language: str) -> list[Case]:
        """
        'Show all open cases involving blunt force, male suspect, rural setting, 2023-2025'
        → SQL query → results
        """
        # Use Gemini to convert natural language to SQLAlchemy filter
        schema_description = """
        Table: cases
        Columns: id, title, crime_type, status (open/closed_cleared/closed_uncleared/cold),
        date_occurred (datetime), location, setting (urban/suburban/rural),
        victim_info, suspect_info, cause (blunt_force/stabbing/gunshot/strangulation/poisoning),
        weapon, modus_operandi, summary
        """

        response = self.model.generate_content(f"""
        Convert this natural language query to a SQLAlchemy filter expression.
        Schema: {schema_description}
        Query: "{natural_language}"

        Return ONLY the Python filter expression, e.g.:
        Case.status == "open", Case.cause == "blunt_force", Case.setting == "rural",
        Case.date_occurred >= datetime(2023, 1, 1), Case.date_occurred <= datetime(2025, 12, 31)
        """)

        # Parse and execute (with safety checks)
        filters = self.parse_filters(response.text)
        results = self.db.query(Case).filter(*filters).all()
        return results
```

## Browserbase — Web Scraping for Corroborating Context

```python
from browserbase import Browserbase

class ForensicScraper:
    """Scrape public records, news, and forensic databases."""

    def __init__(self):
        self.bb = Browserbase(api_key=os.environ["BROWSERBASE_API_KEY"])

    async def search_court_records(self, name: str, jurisdiction: str) -> list:
        """Search public court records for a person."""
        session = await self.bb.create_session()
        page = session.page

        # Navigate to public records
        await page.goto(f"https://www.courtlistener.com/")
        await page.fill("#searchbox", f'"{name}" AND jurisdiction:{jurisdiction}')
        await page.click("#search-button")
        await page.wait_for_selector(".search-results")

        results = await page.evaluate("""
            () => Array.from(document.querySelectorAll('.result')).map(el => ({
                title: el.querySelector('.case-name')?.textContent?.trim(),
                date: el.querySelector('.date')?.textContent?.trim(),
                court: el.querySelector('.court')?.textContent?.trim(),
                url: el.querySelector('a')?.href,
            }))
        """)

        await session.close()
        return results

    async def search_news_archives(self, query: str, date_range: tuple) -> list:
        """Search news archives for corroborating context."""
        session = await self.bb.create_session()
        page = session.page

        # Use Google News archive
        start_date, end_date = date_range
        search_url = (
            f"https://www.google.com/search?q={query}"
            f"&tbs=cdr:1,cd_min:{start_date},cd_max:{end_date}"
            f"&tbm=nws"
        )

        await page.goto(search_url)
        await page.wait_for_selector("#search")

        articles = await page.evaluate("""
            () => Array.from(document.querySelectorAll('.SoaBEf')).map(el => ({
                title: el.querySelector('.MBeuO')?.textContent,
                source: el.querySelector('.NUnG9d span')?.textContent,
                date: el.querySelector('.LfVVr')?.textContent,
                snippet: el.querySelector('.GI74Re')?.textContent,
                url: el.querySelector('a')?.href,
            }))
        """)

        await session.close()
        return articles
```

## Lyria — Audio Case Briefing Generation

```python
# Google's Lyria for generating audio briefings
# (or use ElevenLabs / OpenAI TTS as alternatives)

async def generate_case_briefing(case_analysis: CaseAnalysis) -> bytes:
    """Generate an audio summary for investigators without screen access."""

    # First, use Gemini to create a spoken-word briefing script
    model = genai.GenerativeModel("gemini-2.5-pro")

    script = model.generate_content(f"""
    Create a 2-minute spoken briefing for an investigator based on this case analysis.
    Write it as natural speech (not a report). Include:
    - Case overview (10 seconds)
    - Key findings (30 seconds)
    - Patterns and connections found (30 seconds)
    - Recommended next steps (20 seconds)
    - Any cross-case matches (20 seconds)

    Analysis: {case_analysis.model_dump_json()}
    """).text

    # Generate audio using TTS
    from openai import OpenAI
    client = OpenAI()

    response = client.audio.speech.create(
        model="tts-1-hd",
        voice="onyx",       # Deep, clear voice suitable for briefings
        input=script,
        speed=0.95,          # Slightly slower for clarity
    )

    return response.content  # MP3 bytes
```

## Agent Orchestration — Putting It All Together

```python
from langgraph.graph import StateGraph, END
from typing import TypedDict, Annotated

class InvestigationState(TypedDict):
    case_id: str
    evidence: list
    analysis: dict
    similar_cases: list
    public_records: list
    audio_briefing: bytes
    status: str

def build_investigation_agent():
    graph = StateGraph(InvestigationState)

    # Define nodes
    graph.add_node("ingest_evidence", ingest_evidence_node)
    graph.add_node("analyze_with_gemini", gemini_analysis_node)
    graph.add_node("search_similar_cases", chromadb_search_node)
    graph.add_node("scrape_public_records", browserbase_node)
    graph.add_node("generate_briefing", lyria_briefing_node)
    graph.add_node("human_review", human_review_node)

    # Define edges
    graph.set_entry_point("ingest_evidence")
    graph.add_edge("ingest_evidence", "analyze_with_gemini")

    # After analysis, run similarity search and scraping in parallel
    graph.add_edge("analyze_with_gemini", "search_similar_cases")
    graph.add_edge("analyze_with_gemini", "scrape_public_records")

    # After both complete, generate briefing
    graph.add_edge("search_similar_cases", "generate_briefing")
    graph.add_edge("scrape_public_records", "generate_briefing")

    # Human reviews final output
    graph.add_edge("generate_briefing", "human_review")
    graph.add_edge("human_review", END)

    return graph.compile()
```

## Security & Ethics Checklist

- [ ] All personal data encrypted at rest and in transit
- [ ] Access control: role-based (investigator, supervisor, analyst)
- [ ] Audit logging on ALL queries and data access
- [ ] AI outputs always flagged as "AI-assisted" — never presented as conclusive
- [ ] Human-in-the-loop for all actionable decisions
- [ ] Data retention policies enforced automatically
- [ ] No facial recognition without proper legal authorization
- [ ] Bias monitoring on pattern matching algorithms
- [ ] Chain of custody maintained for digital evidence
- [ ] CJIS (Criminal Justice Information Services) compliance if applicable
