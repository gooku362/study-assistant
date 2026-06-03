from __future__ import annotations

import base64
import mimetypes
from pathlib import Path

from .config import AppConfig, AIEngineConfig


class AIError(RuntimeError):
    pass


class AITutor:
    def __init__(self, config: AppConfig):
        self.config = config

    def set_engine(self, name: str) -> None:
        if self.config.get_engine(name):
            self.config.current_engine_name = name
            self.config.save()

    def set_vision_engine(self, name: str) -> None:
        if self.config.get_engine(name):
            self.config.vision_engine_name = name
            self.config.save()

    def chat(self, prompt: str, image_path: str | Path | None = None, engine_name: str | None = None) -> str:
        engine = self.config.get_engine(engine_name or self.config.current_engine_name)
        if not engine:
            raise AIError("No AI engine is configured. Please open AI Settings and enter model information.")
        return self._chat_with_engine(engine, prompt, image_path)

    def vision_chat(self, prompt: str, image_path: str | Path) -> str:
        engine = self.config.get_engine(self.config.vision_engine_name)
        if not engine:
            raise AIError("No vision model is configured. Please open AI Settings and choose a model that supports images.")
        return self._chat_with_engine(engine, prompt, image_path)

    def _chat_with_engine(self, engine: AIEngineConfig, prompt: str, image_path: str | Path | None = None) -> str:
        try:
            from openai import OpenAI
        except Exception as exc:
            raise AIError("The openai package is missing. Please run: pip install -r requirements.txt") from exc

        api_key = self.config.resolved_api_key(engine)
        if not api_key:
            env_name = self.config.env_key_for(engine.name)
            raise AIError(f"AI engine '{engine.name}' has no API key. Please enter one in AI Settings or set the environment variable {env_name}.")
        if not engine.model:
            raise AIError(f"AI engine '{engine.name}' has no model name configured.")

        try:
            client = OpenAI(api_key=api_key, base_url=engine.base_url or None)
            content: str | list[dict] = prompt
            if image_path:
                path = Path(image_path)
                mime = mimetypes.guess_type(path.name)[0] or "image/png"
                encoded = base64.b64encode(path.read_bytes()).decode("ascii")
                content = [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{encoded}"}},
                ]
            response = client.chat.completions.create(
                model=engine.model,
                messages=[{"role": "user", "content": content}],
                temperature=0.7,
            )
            return response.choices[0].message.content or ""
        except Exception as exc:
            raise AIError(f"{engine.name} call failed: {exc}") from exc
