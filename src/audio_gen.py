import asyncio
import edge_tts
from pathlib import Path
from rich.console import Console

console = Console()

# Voice options — change to preference
VOICE = "en-US-JennyNeural"    # Warm, professional female
# VOICE = "en-US-GuyNeural"    # Male
# VOICE = "en-GB-RyanNeural"   # British male, great for documentary style
# VOICE = "en-US-AriaNeural"   # Expressive female

RATE  = "+0%"   # Speed: -10% slower, +10% faster
PITCH = "+0Hz"  # Pitch: -5Hz deeper, +5Hz higher


async def _synthesize_scene(text: str, output_path: Path, voice: str) -> None:
    communicate = edge_tts.Communicate(text, voice, rate=RATE, pitch=PITCH)
    await communicate.save(str(output_path))


async def _synthesize_all(scenes: list[dict], audio_dir: Path, voice: str) -> list[Path]:
    """Generate audio for each scene in parallel."""
    tasks = []
    paths = []
    for scene in scenes:
        path = audio_dir / f"scene_{scene['scene_number']:02d}.mp3"
        paths.append(path)
        tasks.append(_synthesize_scene(scene["narration"], path, voice))

    await asyncio.gather(*tasks)
    return paths


def generate_scene_audio(scenes: list[dict], output_dir: Path) -> list[Path]:
    """
    Generate one audio file per scene.
    Returns list of audio paths in scene order.
    This allows precise audio/video sync per scene.
    """
    console.print(f"\n[bold purple]Generating voiceover ({VOICE})...[/]")
    output_dir.mkdir(parents=True, exist_ok=True)

    paths = asyncio.run(_synthesize_all(scenes, output_dir, VOICE))

    total_size = sum(p.stat().st_size for p in paths if p.exists()) / 1024
    console.print(f"[green]✓[/] {len(paths)} audio clips generated ({total_size:.0f} KB total)")
    return paths