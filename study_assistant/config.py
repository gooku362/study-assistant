from __future__ import annotations

import json
import os
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

from .paths import config_path


DEFAULT_ENGINE_NAME = "OpenAI-Compatible Model"
DEFAULT_VISION_ENGINE_NAME = "OpenAI-Compatible Vision Model"


@dataclass
class AIEngineConfig:
    name: str
    api_key: str = ""
    base_url: str = ""
    model: str = ""
    supports_vision: bool = False


class AppConfig:
    def __init__(self, path: Path | None = None):
        self.path = path or config_path()
        self.engines: list[AIEngineConfig] = []
        self.current_engine_name = DEFAULT_ENGINE_NAME
        self.vision_engine_name = DEFAULT_VISION_ENGINE_NAME
        self.p2p_port = 8888
        self.load()

    def _default_payload(self) -> dict[str, Any]:
        return {
            "current_engine_name": DEFAULT_ENGINE_NAME,
            "vision_engine_name": DEFAULT_VISION_ENGINE_NAME,
            "p2p_port": 8888,
            "engines": [
                {
                    "name": DEFAULT_ENGINE_NAME,
                    "api_key": "",
                    "base_url": "",
                    "model": "",
                    "supports_vision": False,
                },
                {
                    "name": DEFAULT_VISION_ENGINE_NAME,
                    "api_key": "",
                    "base_url": "",
                    "model": "",
                    "supports_vision": True,
                },
            ],
        }

    def load(self) -> None:
        if not self.path.exists():
            payload = self._default_payload()
            self._apply(payload)
            self.save()
            return
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            payload = self._default_payload()
        self._apply(payload)

    def _apply(self, payload: dict[str, Any]) -> None:
        self.current_engine_name = payload.get("current_engine_name") or DEFAULT_ENGINE_NAME
        self.vision_engine_name = payload.get("vision_engine_name") or DEFAULT_VISION_ENGINE_NAME
        self.p2p_port = int(payload.get("p2p_port") or 8888)
        raw_engines = payload.get("engines") or self._default_payload()["engines"]
        self.engines = [AIEngineConfig(**e) for e in raw_engines]
        if not self.get_engine(self.current_engine_name) and self.engines:
            self.current_engine_name = self.engines[0].name
        if not self.get_engine(self.vision_engine_name):
            vision = next((e for e in self.engines if e.supports_vision), None)
            self.vision_engine_name = (vision or self.engines[0]).name

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "current_engine_name": self.current_engine_name,
            "vision_engine_name": self.vision_engine_name,
            "p2p_port": self.p2p_port,
            "engines": [asdict(e) for e in self.engines],
        }
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def engine_names(self) -> list[str]:
        return [e.name for e in self.engines]

    def get_engine(self, name: str | None) -> AIEngineConfig | None:
        for engine in self.engines:
            if engine.name == name:
                return engine
        return None

    def upsert_engine(self, engine: AIEngineConfig) -> None:
        for i, item in enumerate(self.engines):
            if item.name == engine.name:
                self.engines[i] = engine
                self.save()
                return
        self.engines.append(engine)
        self.save()

    def delete_engine(self, name: str) -> bool:
        if len(self.engines) <= 1:
            return False
        self.engines = [e for e in self.engines if e.name != name]
        if self.current_engine_name == name:
            self.current_engine_name = self.engines[0].name
        if self.vision_engine_name == name:
            vision = next((e for e in self.engines if e.supports_vision), None)
            self.vision_engine_name = (vision or self.engines[0]).name
        self.save()
        return True

    @staticmethod
    def env_key_for(engine_name: str) -> str:
        clean = "".join(ch if ch.isalnum() else "_" for ch in engine_name.upper())
        return f"STUDY_AI_KEY_{clean}"

    def resolved_api_key(self, engine: AIEngineConfig) -> str:
        return os.environ.get(self.env_key_for(engine.name)) or engine.api_key or os.environ.get("OPENAI_API_KEY", "")
