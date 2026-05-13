"""
AI Video Pipeline
-----------------
Usage:
    uv run main.py "Your topic here"
    uv run main.py              # interactive prompt
    uv run main.py --clear-cache "topic"   # delete cached images first
"""

import sys
import os
import shutil
from pathlib import Path
from dotenv import load_dotenv
from groq import Groq
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

load_dotenv()

sys.path.insert(0, str(Path(__file__).parent / "src"))

from script_gen import generate_script
from image_search import fetch_all_images
from audio_gen import generate_scene_audio
from video_builder import build_video

console = Console()
OUTPUT_DIR = Path("outputs")


def print_scene_table(scenes: list[dict]) -> None:
    table = Table(title="Scene Plan", show_header=True, header_style="bold cyan", show_lines=True)
    table.add_column("#",        style="dim",    width=3)
    table.add_column("Duration", style="yellow", width=8)
    table.add_column("Image search",             width=36)
    table.add_column("Narration",                style="white")
    for s in scenes:
        words = len(s["narration"].split())
        est_sec = f"~{words * 60 // 140}s"
        preview = s["narration"][:70] + "..." if len(s["narration"]) > 70 else s["narration"]
        table.add_row(str(s["scene_number"]), est_sec, s["image_query"], preview)
    console.print(table)


def main() -> None:
    console.print(Panel.fit(
        "[bold purple]AI Video Pipeline[/]\n"
        "[dim]Groq · Pexels · Edge-TTS · MoviePy[/]",
        border_style="purple",
    ))

    args = sys.argv[1:]
    clear_cache = "--clear-cache" in args
    if clear_cache:
        args = [a for a in args if a != "--clear-cache"]

    topic = " ".join(args).strip() if args else console.input("\n[bold]Enter video topic:[/] ").strip()
    if not topic:
        console.print("[red]No topic. Exiting.[/]")
        sys.exit(1)

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        console.print("[red]GROQ_API_KEY not set in .env[/]")
        sys.exit(1)

    if clear_cache:
        for d in [OUTPUT_DIR / "images", OUTPUT_DIR / "audio"]:
            if d.exists():
                shutil.rmtree(d)
                console.print(f"[dim]Cleared cache: {d}[/]")

    client = Groq(api_key=api_key)

    # ── Step 1: Script ───────────────────────────────────────────────────────
    data = generate_script(topic, client)
    print_scene_table(data["scenes"])

    total_words = sum(len(s["narration"].split()) for s in data["scenes"])
    est_minutes = total_words / 140
    console.print(f"\n  Estimated video length: [bold]{est_minutes:.1f} minutes[/] ({total_words} words)\n")

    # ── Step 2: Images ───────────────────────────────────────────────────────
    images = fetch_all_images(data["scenes"], OUTPUT_DIR / "images")

    # ── Step 3: Per-scene audio ──────────────────────────────────────────────
    audio_clips = generate_scene_audio(data["scenes"], OUTPUT_DIR / "audio")

    # ── Step 4: Video ────────────────────────────────────────────────────────
    video_path = build_video(
        scenes      = data["scenes"],
        image_paths = images,
        audio_paths = audio_clips,
        output_dir  = OUTPUT_DIR / "video",
        title       = data["title"],
    )

    console.print(Panel.fit(
        f"[bold green]✓ Done![/]\n\n"
        f"[white]{video_path}[/]\n\n"
        f"[dim]{data.get('description', '')}[/]",
        title="Video ready",
        border_style="green",
    ))


if __name__ == "__main__":
    main()