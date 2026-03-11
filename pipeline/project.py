"""Project folder creation and management."""

import json
import re
from datetime import datetime
from pathlib import Path

from .config import PROJECTS_DIR
from .models import Script


def _slugify(text: str) -> str:
    """Convert text to a filesystem-safe slug."""
    slug = text.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s-]+", "_", slug)
    return slug[:50]


def create_project(topic: str) -> Path:
    """Create a new project folder with standard subfolders."""
    date_str = datetime.now().strftime("%Y%m%d")
    folder_name = f"{_slugify(topic)}_{date_str}"
    project_dir = PROJECTS_DIR / folder_name

    for sub in ["script", "audio", "visuals", "exports"]:
        (project_dir / sub).mkdir(parents=True, exist_ok=True)

    return project_dir


def save_script(script: Script, project_dir: Path) -> tuple[Path, Path]:
    """Save script as JSON and readable Markdown. Returns (json_path, md_path)."""
    script_dir = project_dir / "script"
    script_dir.mkdir(parents=True, exist_ok=True)

    # Save JSON
    json_path = script_dir / "script.json"
    json_path.write_text(script.model_dump_json(indent=2), encoding="utf-8")

    # Save Markdown
    md_path = script_dir / "script.md"
    md_lines = [
        f"# {script.title}",
        f"*Grade Level: {script.grade_level} | "
        f"Estimated Duration: {_format_duration(script.total_duration_estimate_sec)}*",
        "",
        f"> {script.summary}",
        "",
        "---",
        "",
    ]

    cumulative = 0.0
    for seg in script.segments:
        start = _format_duration(cumulative)
        end = _format_duration(cumulative + seg.duration_estimate_sec)
        cumulative += seg.duration_estimate_sec

        md_lines.extend([
            f"## {seg.index}. {seg.title} ({start} - {end})",
            "",
            f"**Narration:**",
            f"> {seg.narration}",
            "",
            f"**Whiteboard Visual:**",
            f"{seg.visual_description}",
            "",
            f"**Key Terms:** {', '.join(seg.key_terms)}",
            "",
            "---",
            "",
        ])

    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    return json_path, md_path


def generate_capcut_notes(script: Script, project_dir: Path) -> Path:
    """Generate CapCut import/timeline notes."""
    exports_dir = project_dir / "exports"
    exports_dir.mkdir(parents=True, exist_ok=True)
    notes_path = exports_dir / "capcut_import.txt"

    lines = [
        f"CAPCUT IMPORT GUIDE - {script.title}",
        f"Total Duration: {_format_duration(script.total_duration_estimate_sec)}",
        "=" * 60,
        "",
        "TIMELINE ORDER:",
        "",
    ]

    cumulative = 0.0
    for seg in script.segments:
        start = _format_duration(cumulative)
        audio = seg.audio_file or f"(not yet generated)"
        visual = seg.visual_file or f"(not yet generated)"
        lines.extend([
            f"  [{start}] Segment {seg.index}: {seg.title}",
            f"    Audio:  audio/{Path(audio).name if seg.audio_file else 'pending'}",
            f"    Visual: visuals/{Path(visual).name if seg.visual_file else 'pending'}",
            f"    Duration: ~{seg.duration_estimate_sec:.0f}s",
            "",
        ])
        cumulative += seg.duration_estimate_sec

    lines.extend([
        "EDITING TIPS:",
        "  - Import all audio files first, place in order on the audio track",
        "  - Place matching visual on the video track above each audio segment",
        "  - Add 'draw-on' animation to each visual (CapCut > Effects > Appear)",
        "  - Use 0.3-0.5s crossfade transitions between segments",
        "  - Add subtle zoom/pan to keep visuals dynamic",
        "  - Consider adding a soft background music track at ~10% volume",
        "",
    ])

    notes_path.write_text("\n".join(lines), encoding="utf-8")
    return notes_path


def export_visual_instructions(script: Script, project_dir: Path) -> Path:
    """Export each segment's visual instructions as individual text files."""
    visuals_dir = project_dir / "visuals" / "instructions"
    visuals_dir.mkdir(parents=True, exist_ok=True)

    for seg in script.segments:
        filename = f"{seg.index:02d}_{_slugify(seg.title)}.txt"
        filepath = visuals_dir / filename

        lines = [
            f"SEGMENT {seg.index}: {seg.title}",
            f"Duration: ~{seg.duration_estimate_sec:.0f}s",
            "=" * 50,
            "",
            "WHITEBOARD DRAWING INSTRUCTIONS:",
            "",
            seg.visual_description,
            "",
            "KEY TERMS TO HIGHLIGHT:",
            "",
        ]
        for term in seg.key_terms:
            lines.append(f"  - {term}")

        lines.extend([
            "",
            "MATCHING AUDIO FILE:",
            f"  audio/{seg.index:02d}_{_slugify(seg.title)}.mp3",
            "",
            "NARRATION (for timing reference):",
            "",
            seg.narration,
        ])

        filepath.write_text("\n".join(lines), encoding="utf-8")

    # Also create a combined reference file
    combined_path = visuals_dir / "00_all_instructions.txt"
    combined_lines = [
        f"VISUAL INSTRUCTIONS - {script.title}",
        f"Total Segments: {len(script.segments)}",
        "=" * 60,
        "",
    ]
    for seg in script.segments:
        combined_lines.extend([
            f"--- SEGMENT {seg.index}: {seg.title} (~{seg.duration_estimate_sec:.0f}s) ---",
            "",
            seg.visual_description,
            "",
            f"Key Terms: {', '.join(seg.key_terms)}",
            "",
        ])
    combined_path.write_text("\n".join(combined_lines), encoding="utf-8")

    return visuals_dir


def load_script(project_dir: Path) -> Script:
    """Load a script from a project directory."""
    json_path = project_dir / "script" / "script.json"
    if not json_path.exists():
        raise FileNotFoundError(f"No script found at {json_path}")
    data = json.loads(json_path.read_text(encoding="utf-8"))
    return Script(**data)


def list_projects() -> list[dict]:
    """List all projects with their status."""
    if not PROJECTS_DIR.exists():
        return []

    projects = []
    for p in sorted(PROJECTS_DIR.iterdir()):
        if not p.is_dir():
            continue
        has_script = (p / "script" / "script.json").exists()
        audio_count = len(list((p / "audio").glob("*.mp3"))) if (p / "audio").exists() else 0
        visual_count = len(list((p / "visuals").glob("*"))) if (p / "visuals").exists() else 0

        projects.append({
            "name": p.name,
            "path": str(p),
            "has_script": has_script,
            "audio_files": audio_count,
            "visual_files": visual_count,
        })
    return projects


def find_project(name: str) -> Path:
    """Find a project directory by name (partial match OK)."""
    if not PROJECTS_DIR.exists():
        raise FileNotFoundError("No projects directory found")

    # Exact match first
    exact = PROJECTS_DIR / name
    if exact.exists():
        return exact

    # Partial match
    matches = [p for p in PROJECTS_DIR.iterdir() if p.is_dir() and name.lower() in p.name.lower()]
    if len(matches) == 1:
        return matches[0]
    elif len(matches) > 1:
        names = ", ".join(m.name for m in matches)
        raise ValueError(f"Multiple matches for '{name}': {names}")
    else:
        raise FileNotFoundError(f"No project matching '{name}'")


def _format_duration(seconds: float) -> str:
    """Format seconds as M:SS."""
    m = int(seconds) // 60
    s = int(seconds) % 60
    return f"{m}:{s:02d}"
