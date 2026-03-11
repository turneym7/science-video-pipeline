"""Thumbnail generator for science education videos.

Creates captivating YouTube thumbnails (1280x720) by compositing:
1. An AI-generated whiteboard illustration (DALL-E or Kie AI) as the background
2. A short, bold topic title overlaid on top
3. A small grade-level badge

The result is image-heavy with minimal text — optimised for YouTube click-through.
"""

import re
import time
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter

from .models import Script
from .config import get_config

# ----- constants -----------------------------------------------------------

WIDTH, HEIGHT = 1280, 720

ACCENT_COLORS = [
    "#E74C3C", "#3498DB", "#27AE60",
    "#F39C12", "#8E44AD", "#1ABC9C",
]

FONTS_DIR = Path("C:/Windows/Fonts")
FONT_TITLE = FONTS_DIR / "impact.ttf"
FONT_BADGE = FONTS_DIR / "arialbd.ttf"
FONT_FALLBACK = FONTS_DIR / "arial.ttf"


def _load_font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(str(path), size)
    except OSError:
        try:
            return ImageFont.truetype(str(FONT_FALLBACK), size)
        except OSError:
            return ImageFont.load_default()


def _wrap_text(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    words = text.split()
    lines, current = [], ""
    for word in words:
        test = f"{current} {word}".strip()
        if font.getbbox(test)[2] - font.getbbox(test)[0] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [text]


def _short_topic(script: Script) -> str:
    """Extract a short punchy version of the topic for the thumbnail.

    Strips filler like 'The Amazing Science Behind' and keeps the core subject.
    Aims for max ~4-5 words.
    """
    topic = script.topic.strip()
    # If the topic itself is short, use it
    if len(topic.split()) <= 5:
        return topic.upper()
    # Otherwise try to shorten the title
    title = script.title.strip()
    # Remove common filler patterns
    short = re.sub(r"(?i)^(the\s+)?(amazing|incredible|awesome|wonderful|fascinating)\s+(science\s+)?(behind|of)\s+", "", title)
    short = re.sub(r"(?i)\s*[!?]+\s*$", "", short)
    # If still long, just take first 5 words
    words = short.split()
    if len(words) > 5:
        short = " ".join(words[:5])
    return short.upper()


# ----- AI image generation for thumbnail background ------------------------

def _generate_thumbnail_image_dalle(topic: str, output_path: Path) -> Path:
    """Generate a colourful whiteboard illustration via DALL-E."""
    from openai import OpenAI
    cfg = get_config()
    client = OpenAI(api_key=cfg.openai.api_key)

    prompt = (
        f"A vibrant, colourful whiteboard-style hand-drawn illustration about '{topic}'. "
        "Clean white background like a classroom whiteboard. "
        "Bold colourful sketch drawings with markers in red, blue, green, orange, and purple. "
        "Educational diagram style with fun cartoon-like elements. "
        "No text, no words, no letters, no labels — just drawings and diagrams. "
        "The illustration should fill the entire frame and be visually exciting. "
        "Wide 16:9 aspect ratio."
    )

    response = client.images.generate(
        model="dall-e-3",
        prompt=prompt,
        n=1,
        size="1792x1024",
        quality="standard",
    )

    image_url = response.data[0].url
    img_data = requests.get(image_url, timeout=60).content
    output_path.write_bytes(img_data)
    return output_path


def _generate_thumbnail_image_kie(topic: str, output_path: Path) -> Path:
    """Generate a colourful whiteboard illustration via Kie AI."""
    from .kie_ai import KieAIGenerator
    cfg = get_config()
    gen = KieAIGenerator(
        api_key=cfg.kie_ai.api_key,
        model=cfg.kie_ai.model,
        aspect_ratio="16:9",
        resolution="2K",
    )

    prompt = (
        f"A vibrant colourful whiteboard-style hand-drawn illustration about '{topic}'. "
        "Clean white background like a classroom whiteboard. "
        "Bold colourful sketch drawings with markers in red, blue, green, orange, purple. "
        "Educational fun cartoon diagram style. "
        "No text, no words, no letters — only drawings. "
        "Fill the whole frame, visually exciting."
    )

    return gen.generate(prompt, output_path)


def _generate_placeholder_image(topic: str, output_path: Path) -> Path:
    """Create a colourful placeholder background when no AI generator is available."""
    import math
    import random

    img = Image.new("RGB", (WIDTH, HEIGHT), "#FAFAFA")
    draw = ImageDraw.Draw(img)

    seed = hash(topic) & 0xFFFFFFFF
    rng = random.Random(seed)

    # Faint grid
    for gx in range(0, WIDTH, 50):
        draw.line([(gx, 0), (gx, HEIGHT)], fill="#F0F0F0", width=1)
    for gy in range(0, HEIGHT, 50):
        draw.line([(0, gy), (WIDTH, gy)], fill="#F0F0F0", width=1)

    # Large colourful geometric shapes (like whiteboard doodles)
    for _ in range(15):
        x = rng.randint(50, WIDTH - 50)
        y = rng.randint(50, HEIGHT - 50)
        r = rng.randint(30, 120)
        color = rng.choice(ACCENT_COLORS)
        shape = rng.choice(["circle", "rect", "triangle"])
        if shape == "circle":
            draw.ellipse([x - r, y - r, x + r, y + r], outline=color, width=4)
        elif shape == "rect":
            draw.rectangle([x - r, y - r//2, x + r, y + r//2], outline=color, width=4)
        else:
            draw.polygon([(x, y - r), (x - r, y + r), (x + r, y + r)], outline=color, width=4)

    # Colourful wavy lines
    for _ in range(8):
        color = rng.choice(ACCENT_COLORS)
        points = []
        start_x = rng.randint(0, WIDTH // 2)
        start_y = rng.randint(50, HEIGHT - 50)
        for i in range(20):
            px = start_x + i * 30
            py = start_y + int(40 * math.sin(i * 0.8 + rng.random()))
            points.append((px, py))
        if len(points) >= 2:
            draw.line(points, fill=color, width=3)

    # Big colourful blobs
    for _ in range(5):
        x = rng.randint(100, WIDTH - 100)
        y = rng.randint(100, HEIGHT - 100)
        r = rng.randint(60, 150)
        color = rng.choice(ACCENT_COLORS)
        # Filled circle with low opacity effect (lighter version)
        light_color = color + "33"  # won't work with PIL, so approximate
        draw.ellipse([x - r, y - r, x + r, y + r], fill=None, outline=color, width=6)

    img.save(str(output_path), "PNG")
    return output_path


# ----- text overlay --------------------------------------------------------

def _overlay_text(img: Image.Image, script: Script) -> Image.Image:
    """Overlay short bold title and grade badge on the thumbnail image."""
    # Ensure correct size
    img = img.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(img)

    short_title = _short_topic(script)
    seed = hash(script.topic) & 0xFFFFFFFF

    # Pick accent colour for underline
    accent = ACCENT_COLORS[seed % len(ACCENT_COLORS)]

    # Auto-size title to fit nicely — start large, shrink if needed
    max_text_width = WIDTH - 120
    font_size = 110
    while font_size > 40:
        title_font = _load_font(FONT_TITLE, font_size)
        lines = _wrap_text(short_title, title_font, max_text_width)
        if len(lines) <= 2:
            break
        font_size -= 8

    line_height = int(font_size * 1.15)
    total_text_h = len(lines) * line_height

    # Position title in bottom third (more visually captivating)
    text_top = HEIGHT - total_text_h - 90

    # Draw dark gradient strip behind text for readability
    for y in range(text_top - 30, HEIGHT):
        alpha = min(180, int(180 * (y - (text_top - 30)) / (HEIGHT - (text_top - 30))))
        draw.line([(0, y), (WIDTH, y)], fill=(0, 0, 0, alpha))

    # Re-create draw after potential mode issues — use RGBA overlay
    overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    overlay_draw = ImageDraw.Draw(overlay)

    # Gradient bar behind text
    for y in range(text_top - 40, HEIGHT):
        alpha = min(190, int(190 * (y - (text_top - 40)) / (HEIGHT - (text_top - 40))))
        overlay_draw.line([(0, y), (WIDTH, y)], fill=(0, 0, 0, alpha))

    img = img.convert("RGBA")
    img = Image.alpha_composite(img, overlay)
    draw = ImageDraw.Draw(img)

    # Draw title lines
    for i, line in enumerate(lines):
        y = text_top + i * line_height
        bbox = title_font.getbbox(line)
        text_w = bbox[2] - bbox[0]
        x = (WIDTH - text_w) // 2

        # Black outline for pop
        outline_width = 4
        for ox in range(-outline_width, outline_width + 1):
            for oy in range(-outline_width, outline_width + 1):
                if ox * ox + oy * oy <= outline_width * outline_width:
                    draw.text((x + ox, y + oy), line, fill="black", font=title_font)

        # White main text
        draw.text((x, y), line, fill="white", font=title_font)

        # Colourful accent underline
        underline_y = y + line_height - 10
        draw.rectangle(
            [x, underline_y, x + text_w, underline_y + 6],
            fill=accent,
        )

    # Grade badge (top-right corner)
    grade_text = f" {script.grade_level.upper()} "
    badge_font = _load_font(FONT_BADGE, 28)
    badge_bbox = badge_font.getbbox(grade_text)
    badge_w = badge_bbox[2] - badge_bbox[0] + 24
    badge_h = badge_bbox[3] - badge_bbox[1] + 16
    badge_x = WIDTH - badge_w - 30
    badge_y = 25

    # Badge shadow
    draw.rounded_rectangle(
        [badge_x + 2, badge_y + 2, badge_x + badge_w + 2, badge_y + badge_h + 2],
        radius=badge_h // 2,
        fill=(0, 0, 0, 120),
    )
    draw.rounded_rectangle(
        [badge_x, badge_y, badge_x + badge_w, badge_y + badge_h],
        radius=badge_h // 2,
        fill=accent,
    )
    draw.text((badge_x + 12, badge_y + 4), grade_text, fill="white", font=badge_font)

    # Whiteboard frame (thin white border with coloured corners)
    draw.rounded_rectangle(
        [8, 8, WIDTH - 8, HEIGHT - 8],
        radius=12,
        outline="white",
        width=4,
    )
    # Coloured corner dots
    for i, (cx, cy) in enumerate([(20, 20), (WIDTH - 36, 20), (20, HEIGHT - 36), (WIDTH - 36, HEIGHT - 36)]):
        draw.ellipse([cx, cy, cx + 16, cy + 16], fill=ACCENT_COLORS[i % len(ACCENT_COLORS)])

    return img.convert("RGB")


# ----- public API ----------------------------------------------------------

def generate_thumbnail(
    script: Script,
    output_dir: Path,
    engine: str = "dalle",
) -> Path:
    """Generate a captivating YouTube thumbnail.

    Args:
        script: The video script (used for topic, title, grade level).
        output_dir: Project directory (thumbnail saved at root level).
        engine: Image generator — "dalle", "kie", or "placeholder".

    Returns the path to the saved thumbnail PNG.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "thumbnail.png"
    bg_path = output_dir / "thumbnail_bg.png"

    # Step 1: Generate or create background illustration
    print(f"  Generating thumbnail background ({engine})...")
    try:
        if engine == "dalle":
            _generate_thumbnail_image_dalle(script.topic, bg_path)
        elif engine == "kie":
            _generate_thumbnail_image_kie(script.topic, bg_path)
        else:
            _generate_placeholder_image(script.topic, bg_path)
    except Exception as e:
        print(f"  AI generation failed ({e}), using placeholder...")
        _generate_placeholder_image(script.topic, bg_path)

    # Step 2: Open the background and overlay text
    bg_img = Image.open(str(bg_path))
    final = _overlay_text(bg_img, script)

    # Step 3: Save
    final.save(str(output_path), "PNG", quality=95)
    print(f"  Thumbnail saved: {output_path.name}")

    return output_path
