"""Whiteboard visual generation for video segments."""

import time
from pathlib import Path
from typing import Protocol

import requests
import svgwrite
from openai import OpenAI

from .config import get_config
from .models import Script, Segment


class ImageGenerator(Protocol):
    """Interface for image generation backends."""
    def generate(self, prompt: str, output_path: Path) -> Path: ...


class DalleGenerator:
    """Generates whiteboard-style images using OpenAI DALL-E."""

    def __init__(self, api_key: str, model: str = "dall-e-3", size: str = "1792x1024",
                 quality: str = "standard"):
        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.size = size
        self.quality = quality

    def generate(self, prompt: str, output_path: Path, max_retries: int = 3) -> Path:
        output_path = output_path.with_suffix(".png")

        for attempt in range(max_retries):
            try:
                response = self.client.images.generate(
                    model=self.model,
                    prompt=prompt,
                    n=1,
                    size=self.size,
                    quality=self.quality,
                )

                image_url = response.data[0].url
                img_data = requests.get(image_url, timeout=60).content

                with open(output_path, "wb") as f:
                    f.write(img_data)

                return output_path

            except Exception as e:
                if attempt < max_retries - 1:
                    wait = 2 ** (attempt + 1)
                    print(f"    Retry {attempt + 1}/{max_retries} in {wait}s: {e}")
                    time.sleep(wait)
                else:
                    raise


class WhiteboardPlaceholderGenerator:
    """Generates SVG whiteboard-style placeholders with text descriptions."""

    def __init__(self, background: str = "#FAFAFA", line_color: str = "#2C3E50",
                 accent_colors: list[str] | None = None):
        self.background = background
        self.line_color = line_color
        self.accent_colors = accent_colors or ["#E74C3C", "#3498DB", "#27AE60"]

    def generate(self, prompt: str, output_path: Path, title: str = "",
                 key_terms: list[str] | None = None) -> Path:
        """Generate a whiteboard-style SVG placeholder."""
        output_path = output_path.with_suffix(".svg")
        width, height = 1920, 1080

        dwg = svgwrite.Drawing(str(output_path), size=(width, height))

        # Background
        dwg.add(dwg.rect(insert=(0, 0), size=(width, height), fill=self.background))

        # Border to look like a whiteboard frame
        dwg.add(dwg.rect(
            insert=(20, 20), size=(width - 40, height - 40),
            fill="none", stroke="#CCCCCC", stroke_width=3, rx=10, ry=10,
        ))

        # Title
        if title:
            dwg.add(dwg.text(
                title, insert=(width // 2, 70),
                text_anchor="middle",
                font_size="36px", font_family="Arial, sans-serif",
                fill=self.line_color, font_weight="bold",
            ))
            # Underline
            dwg.add(dwg.line(
                start=(width // 4, 85), end=(3 * width // 4, 85),
                stroke=self.accent_colors[0], stroke_width=2,
            ))

        # Visual description text (wrapped)
        y_offset = 140
        words = prompt.split()
        line = ""
        max_chars = 80
        for word in words:
            if len(line) + len(word) + 1 > max_chars:
                dwg.add(dwg.text(
                    line.strip(), insert=(60, y_offset),
                    font_size="20px", font_family="Arial, sans-serif",
                    fill="#666666", font_style="italic",
                ))
                y_offset += 30
                line = word + " "
            else:
                line += word + " "
        if line.strip():
            dwg.add(dwg.text(
                line.strip(), insert=(60, y_offset),
                font_size="20px", font_family="Arial, sans-serif",
                fill="#666666", font_style="italic",
            ))

        # Key terms at bottom
        if key_terms:
            y_terms = height - 100
            dwg.add(dwg.text(
                "Key Terms:", insert=(60, y_terms),
                font_size="24px", font_family="Arial, sans-serif",
                fill=self.line_color, font_weight="bold",
            ))
            x_offset = 220
            for i, term in enumerate(key_terms):
                color = self.accent_colors[i % len(self.accent_colors)]
                dwg.add(dwg.text(
                    term, insert=(x_offset, y_terms),
                    font_size="24px", font_family="Arial, sans-serif",
                    fill=color, font_weight="bold",
                ))
                x_offset += len(term) * 16 + 40

        # Center placeholder icon (pen drawing on whiteboard)
        cx, cy = width // 2, height // 2
        dwg.add(dwg.text(
            "[WHITEBOARD VISUAL]", insert=(cx, cy),
            text_anchor="middle",
            font_size="48px", font_family="Arial, sans-serif",
            fill="#DDDDDD", font_weight="bold",
        ))

        dwg.save()
        return output_path


def generate_visual_for_segment(
    segment: Segment,
    output_dir: Path,
    generator: ImageGenerator | None = None,
    style_config: dict | None = None,
) -> Path:
    """Generate a whiteboard visual for a segment."""
    output_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{segment.index:02d}_{segment.title.lower().replace(' ', '_')[:40]}"
    output_path = output_dir / filename

    if generator:
        # Use external image generator with whiteboard prompt wrapper
        prompt = (
            "A whiteboard-style hand-drawn illustration on a clean white background. "
            "Black ink line drawing with minimal color accents in red and blue. "
            f"Educational diagram showing: {segment.visual_description}. "
            "Style: simple, clear, like a teacher drawing on a whiteboard. "
            "No photorealism. Clean lines, labeled parts."
        )
        return generator.generate(prompt, output_path)
    else:
        # Use placeholder generator
        cfg = style_config or {}
        placeholder = WhiteboardPlaceholderGenerator(
            background=cfg.get("background", "#FAFAFA"),
            line_color=cfg.get("line_color", "#2C3E50"),
            accent_colors=cfg.get("accent_colors", ["#E74C3C", "#3498DB", "#27AE60"]),
        )
        return placeholder.generate(
            segment.visual_description,
            output_path,
            title=segment.title,
            key_terms=segment.key_terms,
        )


def generate_all_visuals(
    script: Script,
    output_dir: Path,
    generator: ImageGenerator | None = None,
    style_config: dict | None = None,
) -> Script:
    """Generate visuals for all segments. Returns updated script with visual paths."""
    print(f"Generating visuals for {len(script.segments)} segments...")

    for seg in script.segments:
        print(f"  [{seg.index}/{len(script.segments)}] {seg.title}...")
        visual_path = generate_visual_for_segment(seg, output_dir, generator, style_config)
        seg.visual_file = str(visual_path)
        print(f"    -> {visual_path.name}")

    print("Visuals complete.")
    return script


def generate_storyboard(script: Script, output_dir: Path) -> Path:
    """Generate a single storyboard SVG showing all segments in a grid."""
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "storyboard.svg"

    cols = 3
    rows = (len(script.segments) + cols - 1) // cols
    cell_w, cell_h = 600, 340
    padding = 20
    width = cols * cell_w + (cols + 1) * padding
    height = rows * cell_h + (rows + 1) * padding + 60

    dwg = svgwrite.Drawing(str(output_path), size=(width, height))
    dwg.add(dwg.rect(insert=(0, 0), size=(width, height), fill="#FFFFFF"))
    dwg.add(dwg.text(
        f"Storyboard: {script.title}", insert=(width // 2, 40),
        text_anchor="middle", font_size="28px", font_family="Arial",
        fill="#2C3E50", font_weight="bold",
    ))

    for i, seg in enumerate(script.segments):
        row, col = divmod(i, cols)
        x = padding + col * (cell_w + padding)
        y = 60 + padding + row * (cell_h + padding)

        # Cell border
        dwg.add(dwg.rect(
            insert=(x, y), size=(cell_w, cell_h),
            fill="#FAFAFA", stroke="#CCCCCC", stroke_width=1, rx=5,
        ))

        # Segment number and title
        dwg.add(dwg.text(
            f"{seg.index}. {seg.title}", insert=(x + 10, y + 25),
            font_size="18px", font_family="Arial", fill="#2C3E50", font_weight="bold",
        ))

        # Duration
        dwg.add(dwg.text(
            f"~{seg.duration_estimate_sec:.0f}s", insert=(x + cell_w - 10, y + 25),
            text_anchor="end", font_size="14px", font_family="Arial", fill="#999999",
        ))

        # Visual description (truncated)
        desc = seg.visual_description[:200] + ("..." if len(seg.visual_description) > 200 else "")
        y_text = y + 50
        for line_chunk in [desc[j:j+70] for j in range(0, len(desc), 70)]:
            dwg.add(dwg.text(
                line_chunk, insert=(x + 10, y_text),
                font_size="13px", font_family="Arial", fill="#666666",
            ))
            y_text += 18

        # Key terms
        terms_text = ", ".join(seg.key_terms[:4])
        dwg.add(dwg.text(
            terms_text, insert=(x + 10, y + cell_h - 15),
            font_size="14px", font_family="Arial", fill="#E74C3C", font_weight="bold",
        ))

    dwg.save()
    return output_path
