import time
import requests
from pathlib import Path
from PIL import Image
from io import BytesIO
from rich.console import Console
import os
import urllib.parse

console = Console()

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}
TARGET_SIZE = (1280, 720)
MIN_WIDTH   = 400
MIN_HEIGHT  = 300


def crop_and_save(img: Image.Image, save_path: Path) -> bool:
    try:
        img = img.convert("RGB")
        w, h = img.size
        if w < MIN_WIDTH or h < MIN_HEIGHT:
            return False  # Too small — reject
        # Center-crop to 16:9
        target_ratio = 16 / 9
        current_ratio = w / h
        if current_ratio > target_ratio:
            new_w = int(h * target_ratio)
            left = (w - new_w) // 2
            img = img.crop((left, 0, left + new_w, h))
        else:
            new_h = int(w / target_ratio)
            top = (h - new_h) // 2
            img = img.crop((0, top, w, top + new_h))
        img = img.resize(TARGET_SIZE, Image.LANCZOS)
        img.save(save_path, "JPEG", quality=88)
        return True
    except Exception as e:
        console.print(f"    [yellow]Save failed:[/] {e}")
        return False


def download_url(url: str, save_path: Path, extra_headers: dict = None) -> bool:
    try:
        headers = {**HEADERS, **(extra_headers or {})}
        resp = requests.get(url, headers=headers, timeout=15, allow_redirects=True)
        resp.raise_for_status()
        content_type = resp.headers.get("Content-Type", "")
        if "image" not in content_type and "octet" not in content_type:
            return False
        img = Image.open(BytesIO(resp.content))
        return crop_and_save(img, save_path)
    except Exception:
        return False


# ── Source 1: Pexels (best relevance, free key) ─────────────────────────────

def try_pexels(query: str, save_path: Path) -> bool:
    api_key = os.getenv("PEXELS_API_KEY", "")
    if not api_key:
        return False
    try:
        encoded = urllib.parse.quote(query)
        resp = requests.get(
            f"https://api.pexels.com/v1/search?query={encoded}&per_page=10&orientation=landscape",
            headers={"Authorization": api_key},
            timeout=10,
        )
        resp.raise_for_status()
        photos = resp.json().get("photos", [])
        for photo in photos:
            url = photo["src"].get("large2x") or photo["src"].get("large")
            if url and download_url(url, save_path):
                return True
        return False
    except Exception as e:
        console.print(f"    [yellow]Pexels:[/] {e}")
        return False


# ── Source 2: Wikimedia Commons (great for historical/factual) ───────────────

def try_wikimedia(query: str, save_path: Path) -> bool:
    try:
        params = {
            "action": "query",
            "generator": "search",
            "gsrsearch": f"{query} filetype:jpg|jpeg|png",
            "gsrnamespace": "6",
            "gsrlimit": "10",
            "prop": "imageinfo",
            "iiprop": "url|mime|size|dimensions",
            "iiurlwidth": "1280",
            "format": "json",
        }
        resp = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params=params, headers=HEADERS, timeout=12
        )
        resp.raise_for_status()
        pages = resp.json().get("query", {}).get("pages", {})
        for page in pages.values():
            info = page.get("imageinfo", [{}])[0]
            mime = info.get("mime", "")
            if mime not in ("image/jpeg", "image/png"):
                continue
            # Prefer thumburl (resized), fall back to full
            url = info.get("thumburl") or info.get("url", "")
            if not url:
                continue
            if download_url(url, save_path):
                return True
        return False
    except Exception as e:
        console.print(f"    [yellow]Wikimedia:[/] {e}")
        return False


# ── Source 3: Pixabay (free, no-credit images, needs free key) ──────────────

def try_pixabay(query: str, save_path: Path) -> bool:
    api_key = os.getenv("PIXABAY_API_KEY", "")
    if not api_key:
        return False
    try:
        encoded = urllib.parse.quote(query)
        resp = requests.get(
            f"https://pixabay.com/api/?key={api_key}&q={encoded}"
            f"&image_type=photo&orientation=horizontal&min_width=800&per_page=10",
            timeout=10,
        )
        resp.raise_for_status()
        hits = resp.json().get("hits", [])
        for hit in hits:
            url = hit.get("largeImageURL") or hit.get("webformatURL")
            if url and download_url(url, save_path):
                return True
        return False
    except Exception as e:
        console.print(f"    [yellow]Pixabay:[/] {e}")
        return False


# ── Source 4: Picsum (guaranteed fallback, random beautiful photos) ──────────

def try_picsum(query: str, save_path: Path) -> bool:
    seed = abs(hash(query)) % 999 + 1
    url = f"https://picsum.photos/seed/{seed}/1280/720"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15, allow_redirects=True)
        resp.raise_for_status()
        img = Image.open(BytesIO(resp.content))
        return crop_and_save(img, save_path)
    except Exception as e:
        console.print(f"    [yellow]Picsum:[/] {e}")
        return False


# ── Main ─────────────────────────────────────────────────────────────────────

SOURCES = [
    ("Pexels",    try_pexels),
    ("Wikimedia", try_wikimedia),
    ("Pixabay",   try_pixabay),
    ("Picsum",    try_picsum),
]


def search_and_download(query: str, scene_num: int, output_dir: Path) -> Path | None:
    save_path = output_dir / f"scene_{scene_num:02d}.jpg"

    if save_path.exists() and save_path.stat().st_size > 10_000:
        console.print(f"  [dim]↩  Scene {scene_num}: cached[/]")
        return save_path

    console.print(f"  [cyan]Scene {scene_num}:[/] {query!r}")

    for name, fn in SOURCES:
        if fn(query, save_path):
            console.print(f"    [green]✓[/] {name}")
            time.sleep(0.15)
            return save_path
        console.print(f"    [dim]{name}: miss[/]")

    console.print(f"  [red]✗ Scene {scene_num}: all sources failed[/]")
    return None


def fetch_all_images(scenes: list[dict], output_dir: Path) -> list[Path | None]:
    has_pexels   = bool(os.getenv("PEXELS_API_KEY"))
    has_pixabay  = bool(os.getenv("PIXABAY_API_KEY"))

    if not has_pexels and not has_pixabay:
        console.print(
            "\n[yellow]Tip:[/] For relevant images add free API keys to .env:\n"
            "  [cyan]PEXELS_API_KEY[/]  → https://www.pexels.com/api/\n"
            "  [cyan]PIXABAY_API_KEY[/] → https://pixabay.com/api/docs/\n"
            "Falling back to Wikimedia + random photos.\n"
        )

    console.print("\n[bold purple]Fetching images...[/]")
    output_dir.mkdir(parents=True, exist_ok=True)
    return [
        search_and_download(s["image_query"], s["scene_number"], output_dir)
        for s in scenes
    ]