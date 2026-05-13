import numpy as np
from pathlib import Path
from moviepy.editor import (
    ImageClip, AudioFileClip, TextClip,
    concatenate_videoclips, CompositeVideoClip,
)
from rich.console import Console
from rich.progress import track
from PIL import Image, ImageFilter, ImageEnhance
import io

console = Console()

VIDEO_SIZE  = (1280, 720)
FPS         = 24
FADE        = 0.6   # crossfade seconds between clips
ZOOM_AMOUNT = 0.06  # 6% zoom over the clip duration


def load_and_enhance(image_path: Path) -> np.ndarray:
    """Load image, slightly boost contrast/saturation for video."""
    img = Image.open(str(image_path)).convert("RGB")

    # Slight contrast boost
    img = ImageEnhance.Contrast(img).enhance(1.08)
    # Slight saturation boost
    img = ImageEnhance.Color(img).enhance(1.12)

    # Ensure exactly 1280×720
    img = img.resize(VIDEO_SIZE, Image.LANCZOS)
    return np.array(img)


def make_ken_burns(image_path: Path, duration: float, zoom_in: bool = True) -> ImageClip:
    """
    Ken Burns effect using numpy frame-by-frame.
    Avoids moviepy .resize() entirely — no ANTIALIAS bug.
    """
    base = load_and_enhance(image_path)
    W, H = VIDEO_SIZE
    # Source image is larger: we crop into it as we animate
    # Add 10% padding so we have room to zoom/pan
    pad_w = int(W * (1 + ZOOM_AMOUNT))
    pad_h = int(H * (1 + ZOOM_AMOUNT))

    pil = Image.fromarray(base).resize((pad_w, pad_h), Image.LANCZOS)
    padded = np.array(pil)

    def make_frame(t: float) -> np.ndarray:
        progress = t / duration  # 0.0 → 1.0

        if zoom_in:
            # Start wide, zoom in (crop gets smaller = we see less margin)
            crop_w = W + int(ZOOM_AMOUNT * W * (1 - progress))
            crop_h = H + int(ZOOM_AMOUNT * H * (1 - progress))
        else:
            # Start tight, zoom out
            crop_w = W + int(ZOOM_AMOUNT * W * progress)
            crop_h = H + int(ZOOM_AMOUNT * H * progress)

        crop_w = min(crop_w, pad_w)
        crop_h = min(crop_h, pad_h)

        x = (pad_w - crop_w) // 2
        y = (pad_h - crop_h) // 2

        cropped = padded[y:y+crop_h, x:x+crop_w]
        # Resize back to exact output size
        frame = np.array(Image.fromarray(cropped).resize((W, H), Image.LANCZOS))
        return frame

    from moviepy.video.VideoClip import VideoClip
    clip = VideoClip(make_frame=make_frame, duration=duration)
    clip = clip.fadein(FADE).fadeout(FADE)
    return clip


def add_subtitle(text: str, duration: float) -> TextClip:
    """
    Lower-third subtitle bar with the scene narration preview.
    Shows first ~80 chars of narration as a caption.
    """
    # Trim to reasonable length
    if len(text) > 90:
        text = text[:87].rsplit(" ", 1)[0] + "..."

    try:
        txt = TextClip(
            text,
            fontsize=28,
            color="white",
            font="Arial",
            method="caption",
            size=(VIDEO_SIZE[0] - 80, None),
            align="West",
        ).set_duration(duration)

        # Position at bottom with padding
        txt = txt.set_position(("center", VIDEO_SIZE[1] - txt.h - 40))
        txt = txt.fadein(0.4).fadeout(0.4)
        return txt
    except Exception:
        # If TextClip fails (ImageMagick not installed), skip subtitles silently
        return None


def build_scene_clip(
    image_path: Path,
    audio_path: Path,
    narration: str,
    scene_num: int,
    total_scenes: int,
) -> CompositeVideoClip:
    """Build one complete scene: image + ken burns + audio + optional subtitle."""

    audio = AudioFileClip(str(audio_path))
    duration = audio.duration + 0.3  # tiny tail after audio ends

    # Alternate zoom direction per scene for variety
    zoom_in = (scene_num % 2 == 1)
    video = make_ken_burns(image_path, duration, zoom_in=zoom_in)
    video = video.set_audio(audio)

    layers = [video]

    # Add subtitle caption
    subtitle = add_subtitle(narration, duration)
    if subtitle:
        # Semi-transparent dark bar behind text
        from moviepy.editor import ColorClip
        bar_h = subtitle.h + 20
        bar = ColorClip(
            size=(VIDEO_SIZE[0], bar_h),
            color=(0, 0, 0),
            duration=duration,
        ).set_opacity(0.5)
        bar = bar.set_position(("center", VIDEO_SIZE[1] - bar_h - 20))
        bar = bar.fadein(0.4).fadeout(0.4)
        layers.extend([bar, subtitle])

    return CompositeVideoClip(layers, size=VIDEO_SIZE).set_duration(duration)


def build_video(
    scenes: list[dict],
    image_paths: list[Path],
    audio_paths: list[Path],
    output_dir: Path,
    title: str,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)

    # Match up valid scenes
    scene_clips = []
    total_dur = 0.0

    console.print("\n[bold purple]Building video scenes...[/]")

    for i, scene in enumerate(scenes):
        img_path   = image_paths[i] if i < len(image_paths) else None
        audio_path = audio_paths[i] if i < len(audio_paths) else None

        if not img_path or not img_path.exists():
            console.print(f"  [yellow]Scene {scene['scene_number']}: missing image, skipping[/]")
            continue
        if not audio_path or not audio_path.exists():
            console.print(f"  [yellow]Scene {scene['scene_number']}: missing audio, skipping[/]")
            continue

        audio_dur = AudioFileClip(str(audio_path)).duration
        total_dur += audio_dur
        console.print(f"  [dim]Scene {scene['scene_number']}:[/] {audio_dur:.1f}s — {scene['image_query']!r}")

        clip = build_scene_clip(
            img_path, audio_path,
            scene["narration"],
            scene["scene_number"],
            len(scenes),
        )
        scene_clips.append(clip)

    if not scene_clips:
        raise RuntimeError("No valid scenes to render!")

    console.print(f"\n  [bold]Total duration:[/] {total_dur:.1f}s (~{total_dur/60:.1f} min)")
    console.print(f"  [bold]Scenes:[/] {len(scene_clips)}")

    # Concatenate with crossfade overlap
    final = concatenate_videoclips(scene_clips, method="compose", padding=-FADE)

    safe_title = "".join(
        c if c.isalnum() or c in " _-" else "" for c in title
    ).strip().replace(" ", "_")
    out_path = output_dir / f"{safe_title}.mp4"

    console.print(f"\n  [bold]Rendering[/] → {out_path.name}")
    console.print(f"  [dim]This may take 2-4 minutes for a 2-minute video...[/]")

    final.write_videofile(
        str(out_path),
        fps=FPS,
        codec="libx264",
        audio_codec="aac",
        preset="faster",      # Balance: faster than 'medium', better than 'ultrafast'
        threads=4,
        ffmpeg_params=["-crf", "20"],   # Good quality
        logger=None,
    )

    size_mb = out_path.stat().st_size / 1_048_576
    console.print(f"[green]✓[/] Video saved → {out_path}  ({size_mb:.1f} MB)")
    return out_path