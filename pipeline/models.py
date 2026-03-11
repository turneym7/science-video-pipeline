"""Core data models for the science video pipeline."""

from pydantic import BaseModel


class Segment(BaseModel):
    index: int
    title: str
    narration: str
    duration_estimate_sec: float
    visual_description: str
    key_terms: list[str]
    visual_file: str | None = None
    audio_file: str | None = None


class Script(BaseModel):
    topic: str
    grade_level: str
    title: str
    total_duration_estimate_sec: float
    segments: list[Segment]
    summary: str


class VoiceConfig(BaseModel):
    voice_id: str
    model_id: str = "eleven_multilingual_v2"
    stability: float = 0.5
    similarity_boost: float = 0.75
    style: float = 0.0
    output_format: str = "mp3_44100_128"


class ProjectConfig(BaseModel):
    topic: str
    grade_level: str = "elementary"
    max_duration_min: int = 20
    voice: VoiceConfig
    visual_style: str = "whiteboard"
