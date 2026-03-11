"""ElevenLabs text-to-speech integration."""

import re
import time
from pathlib import Path

from elevenlabs import ElevenLabs
from elevenlabs import VoiceSettings

from .config import get_config, get_voice_config
from .models import Script, Segment, VoiceConfig


def _slugify(text: str) -> str:
    slug = text.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s-]+", "_", slug)
    return slug[:40]


def _get_client() -> ElevenLabs:
    cfg = get_config()
    return ElevenLabs(api_key=cfg.elevenlabs.api_key)


def generate_audio_for_segment(
    segment: Segment,
    voice_config: VoiceConfig,
    output_dir: Path,
    max_retries: int = 3,
) -> Path:
    """Generate audio for a single segment. Returns path to saved MP3."""
    client = _get_client()
    output_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{segment.index:02d}_{_slugify(segment.title)}.mp3"
    output_path = output_dir / filename

    voice_settings = VoiceSettings(
        stability=voice_config.stability,
        similarity_boost=voice_config.similarity_boost,
        style=voice_config.style,
    )

    for attempt in range(max_retries):
        try:
            audio_iterator = client.text_to_speech.convert(
                voice_id=voice_config.voice_id,
                text=segment.narration,
                model_id=voice_config.model_id,
                voice_settings=voice_settings,
                output_format=voice_config.output_format,
            )

            with open(output_path, "wb") as f:
                for chunk in audio_iterator:
                    f.write(chunk)

            # Update duration estimate from actual audio length
            try:
                from mutagen.mp3 import MP3
                audio_info = MP3(str(output_path))
                segment.duration_estimate_sec = audio_info.info.length
            except Exception:
                pass  # Keep the estimate if we can't read the file

            return output_path

        except Exception as e:
            if attempt < max_retries - 1:
                wait = 2 ** (attempt + 1)
                print(f"  Retry {attempt + 1}/{max_retries} in {wait}s: {e}")
                time.sleep(wait)
            else:
                raise


def generate_all_audio(script: Script, voice_config: VoiceConfig, output_dir: Path) -> Script:
    """Generate audio for all segments. Returns updated script with audio paths."""
    print(f"Generating audio for {len(script.segments)} segments...")

    for seg in script.segments:
        print(f"  [{seg.index}/{len(script.segments)}] {seg.title}...")
        audio_path = generate_audio_for_segment(seg, voice_config, output_dir)
        seg.audio_file = str(audio_path)
        print(f"    -> {audio_path.name}")

    # Recalculate total duration
    script.total_duration_estimate_sec = sum(s.duration_estimate_sec for s in script.segments)
    print(f"Audio complete. Total duration: {script.total_duration_estimate_sec:.0f}s")
    return script


def list_voices() -> list[dict]:
    """List available ElevenLabs voices."""
    client = _get_client()
    response = client.voices.get_all()
    return [
        {
            "voice_id": v.voice_id,
            "name": v.name,
            "category": getattr(v, "category", "unknown"),
            "description": getattr(v, "description", ""),
        }
        for v in response.voices
    ]


def preview_voice(voice_id: str, sample_text: str = "Welcome to today's science lesson! Let's explore something amazing together.") -> Path:
    """Generate a short preview clip with the given voice."""
    from .models import Segment
    voice_config = get_voice_config(voice_id)
    preview_seg = Segment(
        index=0,
        title="preview",
        narration=sample_text,
        duration_estimate_sec=5.0,
        visual_description="",
        key_terms=[],
    )

    output_dir = Path("./projects/_previews")
    return generate_audio_for_segment(preview_seg, voice_config, output_dir)
