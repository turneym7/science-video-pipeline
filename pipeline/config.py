"""Configuration loading and management."""

import os
import re
from pathlib import Path

import yaml
from pydantic import BaseModel

from .models import VoiceConfig

ROOT_DIR = Path(__file__).resolve().parent.parent
PROJECTS_DIR = ROOT_DIR / "projects"
PROMPTS_DIR = ROOT_DIR / "prompts"
CONFIG_PATH = ROOT_DIR / "config.yaml"


class AnthropicConfig(BaseModel):
    api_key: str
    model: str = "claude-sonnet-4-20250514"


class ElevenLabsConfig(BaseModel):
    api_key: str
    default_voice_id: str = "EXAVITQu4vr4xnSDxMaL"
    model_id: str = "eleven_multilingual_v2"
    voice_settings: dict = {
        "stability": 0.5,
        "similarity_boost": 0.75,
        "style": 0.0,
    }


class OpenAIConfig(BaseModel):
    api_key: str
    dalle_model: str = "dall-e-3"
    image_size: str = "1792x1024"
    quality: str = "standard"


class KieAIConfig(BaseModel):
    api_key: str
    model: str = "nano-banana-2"
    aspect_ratio: str = "16:9"
    resolution: str = "2K"


class GradePreset(BaseModel):
    vocabulary_level: str
    sentence_complexity: str
    max_segment_duration_sec: int
    tone: str


class AppConfig(BaseModel):
    anthropic: AnthropicConfig
    elevenlabs: ElevenLabsConfig
    openai: OpenAIConfig
    kie_ai: KieAIConfig
    grade_presets: dict[str, GradePreset]
    visual_style: dict


def _resolve_env_vars(obj):
    """Recursively resolve ${ENV_VAR} references in config values."""
    if isinstance(obj, str):
        pattern = r"\$\{(\w+)\}"
        match = re.search(pattern, obj)
        if match:
            env_var = match.group(1)
            value = os.environ.get(env_var, "")
            return re.sub(pattern, lambda m: os.environ.get(m.group(1), ""), obj)
        return obj
    elif isinstance(obj, dict):
        return {k: _resolve_env_vars(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_resolve_env_vars(item) for item in obj]
    return obj


_config: AppConfig | None = None


def get_config() -> AppConfig:
    """Load and return the application configuration (cached)."""
    global _config
    if _config is not None:
        return _config

    with open(CONFIG_PATH, "r") as f:
        raw = yaml.safe_load(f)

    resolved = _resolve_env_vars(raw)
    _config = AppConfig(**resolved)
    return _config


def get_voice_config(voice_id: str | None = None) -> VoiceConfig:
    """Build a VoiceConfig from the app config, optionally overriding voice_id."""
    cfg = get_config()
    settings = cfg.elevenlabs.voice_settings
    return VoiceConfig(
        voice_id=voice_id or cfg.elevenlabs.default_voice_id,
        model_id=cfg.elevenlabs.model_id,
        stability=settings.get("stability", 0.5),
        similarity_boost=settings.get("similarity_boost", 0.75),
        style=settings.get("style", 0.0),
    )


def get_grade_preset(grade_level: str) -> GradePreset:
    """Get the preset configuration for a grade level."""
    cfg = get_config()
    if grade_level not in cfg.grade_presets:
        available = ", ".join(cfg.grade_presets.keys())
        raise ValueError(f"Unknown grade level '{grade_level}'. Available: {available}")
    return cfg.grade_presets[grade_level]
