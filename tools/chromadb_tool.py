"""ChromaDB tool — vector similarity search, design library management, semantic queries."""

import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import config

try:
    import chromadb
    HAS_CHROMA = True
except ImportError:
    HAS_CHROMA = False


COLLECTIONS = {
    "designs": "3D scene graph designs and their metadata",
    "references": "Reference image analyses and descriptions",
    "prompts": "User prompts and their resulting designs",
}


def _get_client():
    """Get ChromaDB persistent client."""
    if not HAS_CHROMA:
        raise RuntimeError("chromadb not installed. Run: pip install chromadb")
    return chromadb.PersistentClient(path=config.chromadb_path)


def store_design(scene: dict, description: str = "", metadata: dict = None) -> str:
    """Store a scene graph design in the design library.

    Args:
        scene: Scene graph JSON
        description: Text description for semantic search
        metadata: Optional metadata (style, part count, etc.)

    Returns:
        Document ID
    """
    client = _get_client()
    collection = client.get_or_create_collection(name="designs")

    doc_text = description or scene.get("description", scene.get("name", ""))
    doc_json = json.dumps(scene, sort_keys=True)
    doc_id = hashlib.sha256(doc_json.encode()).hexdigest()[:16]

    meta = {
        "name": scene.get("name", "unknown"),
        "parts_count": len(scene.get("parts", [])),
    }
    if metadata:
        meta.update(metadata)

    collection.upsert(
        documents=[doc_text],
        metadatas=[meta],
        ids=[doc_id],
    )
    return doc_id


def search_similar(query: str, collection_name: str = "designs", n_results: int = 5) -> list:
    """Search for similar designs by semantic text query.

    Args:
        query: Natural language search query
        collection_name: Which collection to search
        n_results: Max results to return

    Returns:
        List of matches with description, metadata, and distance
    """
    client = _get_client()
    collection = client.get_or_create_collection(name=collection_name)

    if collection.count() == 0:
        return []

    results = collection.query(query_texts=[query], n_results=min(n_results, collection.count()))
    matches = []
    for i, doc in enumerate(results["documents"][0]):
        matches.append({
            "id": results["ids"][0][i],
            "description": doc,
            "metadata": results["metadatas"][0][i],
            "distance": results["distances"][0][i],
        })
    return matches


def store_reference(image_path: str, analysis: dict) -> str:
    """Store an image analysis result for future cross-referencing.

    Args:
        image_path: Path to the original image
        analysis: NanoBanana analysis result

    Returns:
        Document ID
    """
    client = _get_client()
    collection = client.get_or_create_collection(name="references")

    doc_text = analysis.get("description", "")
    doc_id = hashlib.sha256(image_path.encode()).hexdigest()[:16]

    meta = {
        "image_path": image_path,
        "style": analysis.get("style", "unknown"),
    }
    colors = analysis.get("colors", [])
    if colors:
        meta["primary_color"] = colors[0].get("name", "unknown")

    collection.upsert(documents=[doc_text], metadatas=[meta], ids=[doc_id])
    return doc_id


def store_prompt(prompt: str, scene: dict) -> str:
    """Store a prompt and its resulting scene for learning/reuse.

    Args:
        prompt: The original user prompt
        scene: The generated scene graph

    Returns:
        Document ID
    """
    client = _get_client()
    collection = client.get_or_create_collection(name="prompts")

    doc_id = hashlib.sha256(prompt.encode()).hexdigest()[:16]
    meta = {
        "name": scene.get("name", "unknown"),
        "parts_count": len(scene.get("parts", [])),
    }

    collection.upsert(documents=[prompt], metadatas=[meta], ids=[doc_id])
    return doc_id


def list_collections() -> dict:
    """List all collections and their document counts."""
    client = _get_client()
    result = {}
    for name in COLLECTIONS:
        try:
            coll = client.get_or_create_collection(name=name)
            result[name] = {"count": coll.count(), "description": COLLECTIONS[name]}
        except Exception:
            result[name] = {"count": 0, "description": COLLECTIONS[name]}
    return result


def delete_design(doc_id: str, collection_name: str = "designs") -> bool:
    """Delete a design by ID from a collection."""
    client = _get_client()
    collection = client.get_or_create_collection(name=collection_name)
    try:
        collection.delete(ids=[doc_id])
        return True
    except Exception:
        return False


def clear_collection(collection_name: str) -> int:
    """Clear all documents from a collection. Returns count of deleted items."""
    client = _get_client()
    collection = client.get_or_create_collection(name=collection_name)
    count = collection.count()
    if count > 0:
        client.delete_collection(name=collection_name)
    return count
