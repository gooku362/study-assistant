from __future__ import annotations

import hashlib
import os
import re
import tempfile
from datetime import datetime
from pathlib import Path

from docx import Document

from .ai_client import AITutor
from .database import StudyDatabase
from .prompts import AIPrompts


def safe_name(text: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "_", text.strip())[:80] or "未命名"


def extract_word_output(text: str) -> str:
    if not text:
        return ""
    match = re.search(r"<word_output>\s*(.*?)\s*</word_output>", text, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return clean_word_text(text)


def clean_word_text(text: str) -> str:
    text = text or ""
    text = re.sub(r"<word_output>\s*|\s*</word_output>", "", text, flags=re.IGNORECASE)
    text = text.replace("\r\n", "\n")
    text = text.replace("$$", "")
    text = re.sub(r"\$(.*?)\$", r"\1", text)
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"^\s*[-*]\s+", "• ", text, flags=re.MULTILINE)
    replacements = {
        r"\mathbf": "",
        r"\mathrm": "",
        r"\left": "",
        r"\right": "",
        r"\cdot": "·",
        r"\times": "×",
        r"\sum": "Σ",
        r"\int": "∫",
        r"\lambda": "λ",
        r"\alpha": "α",
        r"\beta": "β",
        r"\gamma": "γ",
        r"\theta": "θ",
        r"\infty": "∞",
        r"\leq": "≤",
        r"\geq": "≥",
        r"\neq": "≠",
        r"\frac": "frac",
        r"\sqrt": "√",
        "\\": "",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    text = text.replace("{", "(").replace("}", ")")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


class DocumentService:
    CACHE_VERSION = "v2-compact"

    def __init__(self, db: StudyDatabase, ai: AITutor, notes_root: Path):
        self.db = db
        self.ai = ai
        self.notes_root = notes_root

    def note_path(self, k_id: int, content: str) -> Path:
        return self.notes_root / f"{k_id}_{safe_name(content)}"

    def init_empty_doc(self, target_folder: Path, doc_name: str, heading_title: str | None = None) -> Path:
        target_folder.mkdir(parents=True, exist_ok=True)
        doc_path = target_folder / f"{safe_name(doc_name)}.docx"
        if not doc_path.exists():
            doc = Document()
            doc.add_heading(heading_title or doc_name, 0)
            if doc_name.startswith("笔记_"):
                doc.add_paragraph("【点击上方按钮或直接在此粘贴图片、心得】")
            doc.save(doc_path)
        return doc_path

    def append_ai_document(self, target_folder: Path, doc_name: str, title: str, body: str) -> Path:
        target_folder.mkdir(parents=True, exist_ok=True)
        doc_path = target_folder / f"{safe_name(doc_name)}.docx"
        display_body = extract_word_output(body)
        if doc_path.exists():
            doc = Document(doc_path)
        else:
            doc = Document()
            doc.add_heading(doc_name, 0)
        doc.add_heading(title, level=2)
        for chunk in display_body.split("\n"):
            doc.add_paragraph(chunk)
        doc.save(doc_path)
        return doc_path

    def append_question_document(self, target_folder: Path, doc_name: str, title: str, body: str) -> Path:
        target_folder.mkdir(parents=True, exist_ok=True)
        doc_path = target_folder / f"{safe_name(doc_name)}.docx"
        display_body = clean_word_text(extract_word_output(body))
        if doc_path.exists():
            doc = Document(doc_path)
        else:
            doc = Document()
            doc.add_heading(doc_name, 0)
        doc.add_heading(title, level=1)
        for block in display_body.split("\n\n"):
            lines = [line.strip() for line in block.split("\n") if line.strip()]
            if not lines:
                continue
            if len(lines) == 1 and lines[0].startswith("【") and lines[0].endswith("】"):
                doc.add_heading(lines[0].strip("【】"), level=2)
                continue
            for line in lines:
                if line.startswith("【") and line.endswith("】"):
                    doc.add_heading(line.strip("【】"), level=2)
                else:
                    doc.add_paragraph(line)
        doc.save(doc_path)
        return doc_path

    def doc_fingerprint(self, doc_path: Path) -> str:
        stat = doc_path.stat()
        h = hashlib.sha256()
        h.update(self.CACHE_VERSION.encode())
        h.update(str(doc_path.resolve()).encode("utf-8", "ignore"))
        h.update(str(stat.st_mtime_ns).encode())
        h.update(str(stat.st_size).encode())
        return h.hexdigest()

    def image_hash(self, data: bytes) -> str:
        h = hashlib.sha256()
        h.update(self.CACHE_VERSION.encode())
        h.update(data)
        return h.hexdigest()

    def get_cached_doc(self, doc_path: Path, fingerprint: str) -> tuple[str, str] | None:
        cur = self.db.conn.cursor()
        cur.execute(
            "SELECT full_text, summary_text FROM doc_parse_cache WHERE doc_path=? AND fingerprint=?",
            (str(doc_path.resolve()), fingerprint),
        )
        row = cur.fetchone()
        if row:
            return row[0], row[1]
        return None

    def set_cached_doc(self, doc_path: Path, fingerprint: str, full_text: str, summary_text: str) -> None:
        self.db.conn.execute(
            """INSERT OR REPLACE INTO doc_parse_cache
               (doc_path, fingerprint, parsed_at, full_text, summary_text)
               VALUES (?, ?, ?, ?, ?)""",
            (str(doc_path.resolve()), fingerprint, datetime.now().isoformat(timespec="seconds"), full_text, summary_text),
        )
        self.db.conn.commit()

    def get_cached_image(self, image_hash: str) -> str | None:
        engine = self.ai.config.get_engine(self.ai.config.vision_engine_name)
        engine_name = engine.name if engine else ""
        model_name = engine.model if engine else ""
        cur = self.db.conn.cursor()
        cur.execute(
            """SELECT parsed_text FROM image_parse_cache
               WHERE image_hash=? AND engine_name=? AND model_name=?""",
            (image_hash, engine_name, model_name),
        )
        row = cur.fetchone()
        return row[0] if row else None

    def set_cached_image(self, image_hash: str, parsed_text: str) -> None:
        engine = self.ai.config.get_engine(self.ai.config.vision_engine_name)
        engine_name = engine.name if engine else ""
        model_name = engine.model if engine else ""
        self.db.conn.execute(
            """INSERT OR REPLACE INTO image_parse_cache
               (image_hash, engine_name, model_name, parsed_at, parsed_text)
               VALUES (?, ?, ?, ?, ?)""",
            (image_hash, engine_name, model_name, datetime.now().isoformat(timespec="seconds"), parsed_text),
        )
        self.db.conn.commit()

    def make_summary(self, full_text: str, max_chars: int = 3000) -> str:
        if len(full_text) <= max_chars:
            return full_text
        head = full_text[: int(max_chars * 0.65)]
        tail = full_text[-int(max_chars * 0.25) :]
        return f"{head}\n\n【中间内容已在本地完整缓存，此任务使用摘要上下文以节省 token】\n\n{tail}"

    def read_docx(self, doc_path: Path, context_mode: str = "full") -> str:
        if not doc_path.exists():
            return ""
        fingerprint = self.doc_fingerprint(doc_path)
        cached = self.get_cached_doc(doc_path, fingerprint)
        if cached:
            full, summary = cached
            return full if context_mode == "full" else summary

        doc = Document(doc_path)
        text_content = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        image_results: list[str] = []
        image_index = 1

        for rel in doc.part._rels.values():
            if "image" not in rel.target_ref:
                continue
            img_data = rel.target_part.blob
            img_hash = self.image_hash(img_data)
            parsed = self.get_cached_image(img_hash)
            if parsed is None:
                suffix = Path(rel.target_ref).suffix or ".png"
                fd, tmp_name = tempfile.mkstemp(prefix="study_vision_", suffix=suffix)
                os.close(fd)
                tmp_path = Path(tmp_name)
                try:
                    tmp_path.write_bytes(img_data)
                    parsed = self.ai.vision_chat(AIPrompts.analyze_image(), tmp_path)
                finally:
                    try:
                        tmp_path.unlink(missing_ok=True)
                    except Exception:
                        pass
                self.set_cached_image(img_hash, parsed or "")
            image_results.append(f"[图片 {image_index} AI深度解析内容]:\n{parsed}")
            image_index += 1

        full_context = f"【文档文字】:\n{text_content}\n"
        if image_results:
            full_context += "\n【文档内嵌图片解析】:\n" + "\n\n".join(image_results)
        summary = self.make_summary(full_context)
        self.set_cached_doc(doc_path, fingerprint, full_context, summary)
        return full_context if context_mode == "full" else summary
