"""CapCut draft assembly using pyCapCut."""

import re
from pathlib import Path

import pycapcut as cc
from mutagen.mp3 import MP3
from pycapcut.track import TrackType

from .models import Script

DEFAULT_DRAFTS_DIR = Path.home() / "AppData" / "Local" / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft"


def assemble_draft(
    script: Script,
    project_dir: Path,
    draft_name: str | None = None,
    drafts_dir: Path | None = None,
) -> Path:
    """Assemble a CapCut draft with all media on the timeline.

    Places images on the video track and audio on the audio track,
    matched and in order. Add transitions manually in CapCut
    (click between clips > pick transition > Apply to All).
    """
    drafts_dir = drafts_dir or DEFAULT_DRAFTS_DIR
    if not drafts_dir.exists():
        raise FileNotFoundError(
            f"CapCut drafts folder not found at {drafts_dir}. "
            "Make sure CapCut Desktop is installed and has been opened at least once."
        )

    draft_name = draft_name or re.sub(r'[<>:"/\\|?*]', '', script.title)[:50].strip()

    folder = cc.DraftFolder(str(drafts_dir))
    draft = folder.create_draft(draft_name, 1920, 1080, fps=30, allow_replace=True)
    draft.add_track(TrackType.video)
    draft.add_track(TrackType.audio)

    audio_dir = project_dir / "audio"
    visuals_dir = project_dir / "visuals"

    cumulative_us = 0

    for seg in script.segments:
        audio_path = _find_segment_file(audio_dir, seg.index, [".mp3", ".wav"])
        visual_path = _find_segment_file(visuals_dir, seg.index, [".png", ".jpg", ".jpeg"])

        if not audio_path:
            print(f"  Warning: No audio for segment {seg.index}, skipping")
            continue

        # Get actual audio duration
        try:
            audio_info = MP3(str(audio_path))
            duration_us = int(audio_info.info.length * 1_000_000) - 1000
        except Exception:
            duration_us = int(seg.duration_estimate_sec * 1_000_000) - 1000

        # Add image on video track
        if visual_path:
            video_range = cc.Timerange(cumulative_us, duration_us)
            video_seg = cc.VideoSegment(str(visual_path), video_range)
            draft.add_segment(video_seg)

        # Add audio on audio track
        audio_range = cc.Timerange(cumulative_us, duration_us)
        audio_seg = cc.AudioSegment(str(audio_path), audio_range)
        draft.add_segment(audio_seg)

        cumulative_us += duration_us

    draft.save()

    draft_path = drafts_dir / draft_name
    print(f"CapCut draft saved: {draft_path}")
    return draft_path


def _find_segment_file(directory: Path, index: int, extensions: list[str]) -> Path | None:
    if not directory.exists():
        return None
    prefix = f"{index:02d}_"
    for f in directory.iterdir():
        if f.name.startswith(prefix) and f.suffix.lower() in extensions:
            return f
    return None
