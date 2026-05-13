import json
import re
from groq import Groq
from rich.console import Console

console = Console()

SYSTEM_PROMPT = """You are a professional YouTube video scriptwriter. Given a topic, write a
detailed, engaging video script that is AT LEAST 2 minutes long when read aloud at a natural pace
(approximately 280-320 words of narration minimum).

Structure the video into 8-10 scenes. Each scene should have:
- A solid paragraph of narration (30-45 words each) — enough to fill ~15-20 seconds
- A very specific, visual image search query (4-6 words, concrete nouns, no abstract terms)
  Good: "vintage IBM mainframe computer room 1960s"
  Bad: "internet history technology"

Return ONLY valid JSON, no markdown, no code fences:
{
  "title": "Compelling YouTube title here",
  "description": "2-3 sentence video description for YouTube",
  "scenes": [
    {
      "scene_number": 1,
      "narration": "Full narration paragraph for this scene. Make it rich and detailed, at least 35 words.",
      "image_query": "specific visual search query with concrete nouns"
    }
  ]
}

Rules:
- Total narration across ALL scenes must be 300+ words
- Each scene narration: 30-45 words minimum
- Image queries: specific, visual, concrete. Think like a photographer searching stock photos.
- Narration tone: documentary style, engaging, educational
- NO scene should have narration under 25 words"""


def clean_json(raw: str) -> str:
    """Strip markdown fences and stray text before/after JSON."""
    raw = raw.strip()
    # Remove ```json ... ``` or ``` ... ```
    raw = re.sub(r"^```[a-z]*\n?", "", raw)
    raw = re.sub(r"\n?```$", "", raw)
    # Find the JSON object
    start = raw.find("{")
    end = raw.rfind("}") + 1
    if start != -1 and end > start:
        raw = raw[start:end]
    return raw.strip()


def validate_script(data: dict) -> dict:
    """Ensure script meets minimum length requirements, fix if short."""
    scenes = data.get("scenes", [])
    total_words = sum(len(s.get("narration", "").split()) for s in scenes)

    if total_words < 280:
        console.print(f"  [yellow]⚠ Script too short ({total_words} words), requesting longer version...[/]")
        return None  # Signal to retry

    for i, scene in enumerate(scenes):
        words = len(scene.get("narration", "").split())
        if words < 20:
            console.print(f"  [yellow]⚠ Scene {i+1} too short ({words} words)[/]")

    console.print(f"  [dim]Total narration: {total_words} words (~{total_words//140:.0f}m{(total_words%140)*60//140:.0f}s)[/]")
    return data


def generate_script(topic: str, client: Groq, retries: int = 2) -> dict:
    console.print(f"[bold purple]Generating script for:[/] {topic}")

    for attempt in range(retries + 1):
        if attempt > 0:
            console.print(f"  [dim]Retry {attempt}/{retries}...[/]")

        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",  # Better model for longer scripts
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Write a detailed 2+ minute YouTube video script about: {topic}"},
            ],
            temperature=0.75,
            max_tokens=3000,
        )

        raw = response.choices[0].message.content
        raw = clean_json(raw)

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            console.print(f"  [red]JSON parse error:[/] {e}")
            continue

        result = validate_script(data)
        if result:
            console.print(f"[green]✓[/] Script ready: [bold]{data['title']}[/] — {len(data['scenes'])} scenes")
            return result

    # Last resort: return whatever we have
    console.print("[yellow]Using last generated script despite length issues[/]")
    return data