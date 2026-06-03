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
            raise AIError("未配置可用 AI 引擎，请先在“AI 设置”中填写模型信息。")
        return self._chat_with_engine(engine, prompt, image_path)

    def vision_chat(self, prompt: str, image_path: str | Path) -> str:
        engine = self.config.get_engine(self.config.vision_engine_name)
        if not engine:
            raise AIError("未配置视觉模型，请先在“AI 设置”中指定支持图片的模型。")
        return self._chat_with_engine(engine, prompt, image_path)

    def _chat_with_engine(self, engine: AIEngineConfig, prompt: str, image_path: str | Path | None = None) -> str:
        try:
            from openai import OpenAI
        except Exception as exc:
            raise AIError("缺少 openai 依赖，请运行 pip install -r requirements.txt") from exc

        api_key = self.config.resolved_api_key(engine)
        if not api_key:
            env_name = self.config.env_key_for(engine.name)
            raise AIError(f"AI 引擎【{engine.name}】没有 API Key。请在 AI 设置中填写，或设置环境变量 {env_name}。")
        if not engine.model:
            raise AIError(f"AI 引擎【{engine.name}】没有填写模型名。")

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
            raise AIError(f"{engine.name} 调用失败：{exc}") from exc
