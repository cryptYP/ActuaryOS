"""Browserbase tool — headless browser scraping for reference images, product pages, and design inspiration."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import config

try:
    from browserbase import Browserbase
    HAS_BROWSERBASE = True
except ImportError:
    HAS_BROWSERBASE = False


def _get_client():
    """Get Browserbase client."""
    if not HAS_BROWSERBASE:
        raise RuntimeError("browserbase not installed. Run: pip install browserbase")
    api_key = config.browserbase_api_key
    if not api_key:
        raise RuntimeError("BROWSERBASE_API_KEY not set")
    return Browserbase(api_key=api_key)


def scrape_page(url: str, selectors: list[str] = None) -> dict:
    """Scrape a web page and extract structured content.

    Args:
        url: Page URL to scrape
        selectors: Optional CSS selectors to extract specific elements

    Returns:
        Dict with title, text content, images, and selected elements
    """
    bb = _get_client()
    session = bb.sessions.create()

    try:
        browser = session.connect()
        page = browser.new_page()
        page.goto(url, wait_until="networkidle")

        result = {
            "url": url,
            "title": page.title(),
            "text": page.inner_text("body")[:5000],
            "images": [],
            "selected": {},
        }

        # Extract all images
        images = page.query_selector_all("img")
        for img in images[:20]:
            src = img.get_attribute("src")
            alt = img.get_attribute("alt") or ""
            if src:
                result["images"].append({"src": src, "alt": alt})

        # Extract specific selectors if provided
        if selectors:
            for sel in selectors:
                elements = page.query_selector_all(sel)
                result["selected"][sel] = [el.inner_text() for el in elements[:10]]

        return result
    finally:
        session.close()


def screenshot_page(url: str, output_path: str, full_page: bool = False,
                    viewport_width: int = 1920, viewport_height: int = 1080) -> str:
    """Take a screenshot of a web page.

    Args:
        url: Page URL
        output_path: Where to save the screenshot
        full_page: Capture full scrollable page
        viewport_width/height: Browser viewport size

    Returns:
        Path to saved screenshot
    """
    bb = _get_client()
    session = bb.sessions.create()

    try:
        browser = session.connect()
        page = browser.new_page()
        page.set_viewport_size({"width": viewport_width, "height": viewport_height})
        page.goto(url, wait_until="networkidle")

        os.makedirs(os.path.dirname(os.path.abspath(output_path)) or ".", exist_ok=True)
        page.screenshot(path=output_path, full_page=full_page)
        return output_path
    finally:
        session.close()


def scrape_product_images(url: str, output_dir: str) -> list[str]:
    """Scrape product images from a page and download them locally.

    Args:
        url: Product page URL
        output_dir: Directory to save images

    Returns:
        List of saved image paths
    """
    bb = _get_client()
    session = bb.sessions.create()

    try:
        browser = session.connect()
        page = browser.new_page()
        page.goto(url, wait_until="networkidle")

        os.makedirs(output_dir, exist_ok=True)
        saved = []

        images = page.query_selector_all("img")
        for i, img in enumerate(images[:10]):
            src = img.get_attribute("src")
            if not src or not any(src.lower().endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".webp")):
                continue

            try:
                import urllib.request
                ext = os.path.splitext(src.split("?")[0])[1] or ".jpg"
                out_path = os.path.join(output_dir, f"product_{i}{ext}")
                urllib.request.urlretrieve(src, out_path)
                saved.append(out_path)
            except Exception:
                continue

        return saved
    finally:
        session.close()


def scrape_design_inspiration(query: str, source: str = "dribbble") -> list[dict]:
    """Search design inspiration sites for reference material.

    Args:
        query: Design search query
        source: Site to search (dribbble, behance, pinterest)

    Returns:
        List of results with title, url, image_url
    """
    urls = {
        "dribbble": f"https://dribbble.com/search/{query.replace(' ', '-')}",
        "behance": f"https://www.behance.net/search/projects?search={query.replace(' ', '+')}",
        "pinterest": f"https://www.pinterest.com/search/pins/?q={query.replace(' ', '+')}",
    }

    if source not in urls:
        raise ValueError(f"Unknown source: {source}. Choose from: {list(urls.keys())}")

    bb = _get_client()
    session = bb.sessions.create()

    try:
        browser = session.connect()
        page = browser.new_page()
        page.goto(urls[source], wait_until="networkidle")

        results = []
        images = page.query_selector_all("img")
        for img in images[:15]:
            src = img.get_attribute("src")
            alt = img.get_attribute("alt") or ""
            if src and len(alt) > 3:
                results.append({"title": alt, "image_url": src, "source": source})

        return results
    finally:
        session.close()
