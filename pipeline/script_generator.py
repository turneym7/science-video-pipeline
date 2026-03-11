"""Script generation using Claude API."""

import json

import anthropic

from .config import get_config, get_grade_preset, PROMPTS_DIR
from .models import Script


def _build_system_prompt(grade_level: str, max_duration_min: int) -> str:
    """Load and populate the system prompt template."""
    template_path = PROMPTS_DIR / "script_system.md"
    template = template_path.read_text(encoding="utf-8")

    preset = get_grade_preset(grade_level)
    grade_instructions = (
        f"Target: {grade_level} level\n"
        f"Vocabulary: {preset.vocabulary_level}\n"
        f"Sentences: {preset.sentence_complexity}\n"
        f"Tone: {preset.tone}\n"
        f"Max segment duration: {preset.max_segment_duration_sec} seconds"
    )

    return template.replace("{grade_instructions}", grade_instructions).replace(
        "{max_duration_min}", str(max_duration_min)
    )


def generate_script(topic: str, grade_level: str, max_duration_min: int = 20) -> Script:
    """Generate a full educational script from a topic."""
    cfg = get_config()
    client = anthropic.Anthropic(api_key=cfg.anthropic.api_key)

    system_prompt = _build_system_prompt(grade_level, max_duration_min)
    max_words = max_duration_min * 150  # ~150 words/min speaking rate

    user_prompt = (
        f"Create an educational whiteboard animation script about: {topic}\n\n"
        f"Grade level: {grade_level}\n"
        f"Maximum duration: {max_duration_min} minutes (~{max_words} words of narration total)\n\n"
        f"Remember: output ONLY valid JSON, no markdown fences or extra text."
    )

    response = client.messages.create(
        model=cfg.anthropic.model,
        max_tokens=4096,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )

    raw_text = response.content[0].text.strip()

    # Strip markdown fences if Claude added them despite instructions
    if raw_text.startswith("```"):
        lines = raw_text.split("\n")
        # Remove first line (```json) and last line (```)
        lines = [l for l in lines[1:] if l.strip() != "```"]
        raw_text = "\n".join(lines)

    data = json.loads(raw_text)
    return Script(**data)


def regenerate_segment(script: Script, segment_index: int, feedback: str) -> Script:
    """Re-generate a single segment with user feedback."""
    cfg = get_config()
    client = anthropic.Anthropic(api_key=cfg.anthropic.api_key)

    segment = None
    for seg in script.segments:
        if seg.index == segment_index:
            segment = seg
            break
    if segment is None:
        raise ValueError(f"Segment {segment_index} not found in script")

    system_prompt = _build_system_prompt(script.grade_level, 20)

    user_prompt = (
        f"Here is a segment from an educational script about '{script.topic}':\n\n"
        f"Segment {segment.index}: {segment.title}\n"
        f"Narration: {segment.narration}\n"
        f"Visual: {segment.visual_description}\n\n"
        f"User feedback: {feedback}\n\n"
        f"Please rewrite ONLY this segment, keeping the same JSON structure for a single segment object:\n"
        f'{{"index": {segment.index}, "title": "...", "narration": "...", '
        f'"duration_estimate_sec": 0, "visual_description": "...", "key_terms": [...]}}\n\n'
        f"Output ONLY the JSON object, no markdown fences."
    )

    response = client.messages.create(
        model=cfg.anthropic.model,
        max_tokens=2048,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )

    raw_text = response.content[0].text.strip()
    if raw_text.startswith("```"):
        lines = raw_text.split("\n")
        lines = [l for l in lines[1:] if l.strip() != "```"]
        raw_text = "\n".join(lines)

    new_seg_data = json.loads(raw_text)

    # Replace the segment in the script
    new_segments = []
    for seg in script.segments:
        if seg.index == segment_index:
            from .models import Segment
            new_segments.append(Segment(**new_seg_data))
        else:
            new_segments.append(seg)

    # Recalculate total duration
    total = sum(s.duration_estimate_sec for s in new_segments)

    return script.model_copy(update={
        "segments": new_segments,
        "total_duration_estimate_sec": total,
    })
