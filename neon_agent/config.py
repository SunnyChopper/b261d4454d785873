"""Environment configuration for NEON agent."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    cerebras_api_key: str
    cerebras_model: str
    neon_ws_url: str
    neon_code: str
    crew_manifest_path: Path

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            cerebras_api_key=os.getenv("CEREBRAS_API_KEY", ""),
            cerebras_model=os.getenv("CEREBRAS_MODEL", "llama-3.3-70b"),
            neon_ws_url=os.getenv(
                "NEON_WS_URL",
                "wss://neonhealth.software/agent-puzzle/challenge",
            ),
            neon_code=os.getenv("NEON_CODE", ""),
            crew_manifest_path=Path(
                os.getenv("CREW_MANIFEST_PATH", "./crew_manifest.txt")
            ),
        )


def get_settings() -> Settings:
    return Settings.from_env()
