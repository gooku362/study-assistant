from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


QUESTION_TYPE_ALIASES = {
    "证明题": "proof",
    "证明": "proof",
    "proof": "proof",
    "计算题": "calculation",
    "计算": "calculation",
    "calculation": "calculation",
    "概念题": "concept_check",
    "概念辨析": "concept_check",
    "concept_check": "concept_check",
    "构造题": "construction",
    "construction": "construction",
    "综合题": "comprehensive",
    "comprehensive": "comprehensive",
    "建模题": "modeling",
    "modeling": "modeling",
    "比较题": "comparison",
    "comparison": "comparison",
}

SOURCE_TYPE_ALIASES = {
    "manual": "manual",
    "手动": "manual",
    "real_exam": "real_exam",
    "真题": "real_exam",
    "exam": "real_exam",
    "ai_generated": "ai_generated",
    "ai": "ai_generated",
    "ai_variant": "ai_variant",
    "改编": "ai_variant",
    "web_collected": "web_collected",
    "web": "web_collected",
}


@dataclass
class ImportReport:
    imported: int = 0
    skipped: int = 0
    repaired: int = 0
    messages: list[str] | None = None

    def add(self, message: str) -> None:
        if self.messages is None:
            self.messages = []
        self.messages.append(message)


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if value in (None, ""):
        return []
    return [value]


def _clean_text(value: Any, default: str = "") -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default


def _bounded_int(value: Any, default: int, low: int = 1, high: int = 5) -> int:
    try:
        return max(low, min(high, int(float(value))))
    except (TypeError, ValueError):
        text = str(value).strip().lower()
        if text in {"低", "easy", "simple"}:
            return max(low, min(high, 2))
        if text in {"中", "中等", "medium", "normal"}:
            return max(low, min(high, 3))
        if text in {"高", "难", "hard", "difficult"}:
            return max(low, min(high, 4))
        return default


def _bounded_float(value: Any, default: float, low: float = 0.0, high: float = 1.0) -> float:
    try:
        return max(low, min(high, float(value)))
    except (TypeError, ValueError):
        return default


def _normalize_type(value: Any) -> str:
    text = _clean_text(value, "comprehensive")
    return QUESTION_TYPE_ALIASES.get(text, QUESTION_TYPE_ALIASES.get(text.lower(), text.lower().replace(" ", "_")))


def _normalize_source(value: Any) -> str:
    text = _clean_text(value, "manual")
    return SOURCE_TYPE_ALIASES.get(text, SOURCE_TYPE_ALIASES.get(text.lower(), "manual"))


def load_json_questions(path: str | Path) -> list[dict[str, Any]]:
    raw = Path(path).read_text(encoding="utf-8-sig")
    data = json.loads(raw)
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        if isinstance(data.get("questions"), list):
            return [x for x in data["questions"] if isinstance(x, dict)]
        return [data]
    return []


def normalize_question(data: dict[str, Any], default_subject: str = "") -> tuple[dict[str, Any] | None, bool, str]:
    repaired = False
    source = _as_dict(data.get("source_metadata"))
    text = _as_dict(data.get("extracted_text"))
    surface = _as_dict(data.get("surface_tags"))
    profile = _as_dict(data.get("profile_tags"))
    quality = _as_dict(data.get("quality_control"))

    content = _clean_text(text.get("content"))
    if not content:
        return None, repaired, "缺少题干 content"

    subject = _clean_text(surface.get("subject"), default_subject or "未分类题库")
    if "subject" not in surface:
        repaired = True

    source_type = _normalize_source(source.get("source_type"))
    question_type = _normalize_type(surface.get("question_type"))
    difficulty = _bounded_int(surface.get("difficulty"), 3)
    exam_value = _bounded_int(surface.get("exam_value"), 3)

    concept_links = []
    for item in _as_list(data.get("concept_links")):
        if not isinstance(item, dict):
            item = {"concept": item}
            repaired = True
        concept = _clean_text(item.get("concept"))
        if not concept:
            continue
        role = _clean_text(item.get("role"), "main").lower()
        if role not in {"main", "secondary", "prerequisite", "trap", "related"}:
            role = "related"
            repaired = True
        concept_links.append(
            {
                "concept": concept,
                "role": role,
                "weight": _bounded_float(item.get("weight"), 0.6),
                "evidence": _clean_text(item.get("evidence")),
            }
        )
    if not concept_links:
        concept_links.append({"concept": subject, "role": "main", "weight": 0.4, "evidence": "由学科兜底生成"})
        repaired = True

    normalized = {
        "raw_json": data,
        "source_metadata": {
            "source_type": source_type,
            "university": _clean_text(source.get("university"), "unknown"),
            "faculty": _clean_text(source.get("faculty")),
            "question_id": _clean_text(source.get("question_id")),
            "source_url": _clean_text(source.get("source_url")),
            "source_confidence": _bounded_float(source.get("source_confidence"), 0.5),
        },
        "extracted_text": {
            "language": _clean_text(text.get("language"), "unknown"),
            "content": content,
            "answer_or_solution": text.get("answer_or_solution"),
            "answer_status": _clean_text(text.get("answer_status"), "missing"),
            "content_confidence": _bounded_float(text.get("content_confidence"), 0.8),
        },
        "surface_tags": {
            "subject": subject,
            "question_type": question_type,
            "difficulty": difficulty,
            "exam_value": exam_value,
        },
        "concept_links": concept_links,
        "profile_tags": {
            "tricks": [_clean_text(x) for x in _as_list(profile.get("tricks")) if _clean_text(x)],
            "reasoning_patterns": [_clean_text(x) for x in _as_list(profile.get("reasoning_patterns")) if _clean_text(x)],
            "difficulty_drivers": [_clean_text(x) for x in _as_list(profile.get("difficulty_drivers")) if _clean_text(x)],
            "variation_axes": [_clean_text(x) for x in _as_list(profile.get("variation_axes")) if _clean_text(x)],
            "style_features": [_clean_text(x) for x in _as_list(profile.get("style_features")) if _clean_text(x)],
        },
        "quality_control": {
            "is_valid_question": bool(quality.get("is_valid_question", True)),
            "ambiguity_notes": _clean_text(quality.get("ambiguity_notes")),
            "needs_human_review": bool(quality.get("needs_human_review", False)),
        },
    }
    return normalized, repaired, ""
