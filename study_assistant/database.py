from __future__ import annotations

import sqlite3
import json
from datetime import date, timedelta
from math import exp, log
from pathlib import Path
from typing import Iterable

from .adaptive import AdaptiveEngine
from .paths import db_path
from .question_bank import ImportReport, load_json_questions, normalize_question
from .scheduler import DEFAULT_SCHEDULE_DAYS, ReviewSettings, build_balanced_schedule, build_daily_plan, retrievability_after, score_to_recall


ROLLING_SCHEDULE_DAYS = DEFAULT_SCHEDULE_DAYS


class StudyDatabase:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.init_db()

    def init_db(self) -> None:
        cur = self.conn.cursor()
        cur.execute(
            """CREATE TABLE IF NOT EXISTS knowledge (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT,
                date_learned DATE,
                next_review_date DATE,
                reps INTEGER DEFAULT 0,
                interval INTEGER DEFAULT 0,
                efactor REAL DEFAULT 2.5,
                parent_id INTEGER DEFAULT NULL,
                mastery INTEGER DEFAULT 2,
                reflection TEXT DEFAULT '',
                tag TEXT DEFAULT '未分类',
                importance INTEGER DEFAULT 3,
                estimated_minutes INTEGER DEFAULT 0,
                wrong_count INTEGER DEFAULT 0,
                low_score_streak INTEGER DEFAULT 0,
                relearn_flag INTEGER DEFAULT 0,
                last_review_date DATE DEFAULT NULL,
                half_life REAL DEFAULT 3.0,
                difficulty REAL DEFAULT 0.5,
                last_score INTEGER DEFAULT NULL
            )"""
        )
        cur.execute("CREATE TABLE IF NOT EXISTS daily_logs (log_date DATE PRIMARY KEY, reflection TEXT)")
        cur.execute(
            """CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )"""
        )
        cur.execute(
            """CREATE TABLE IF NOT EXISTS subject_weights (
                tag TEXT PRIMARY KEY,
                weight INTEGER NOT NULL DEFAULT 3
            )"""
        )
        cur.execute(
            """CREATE TABLE IF NOT EXISTS review_plan (
                knowledge_id INTEGER PRIMARY KEY,
                original_due_date DATE NOT NULL,
                scheduled_date DATE NOT NULL,
                reason TEXT DEFAULT '',
                risk_score REAL DEFAULT 0,
                priority_score REAL DEFAULT 0,
                estimated_minutes INTEGER DEFAULT 0,
                status TEXT DEFAULT 'pending'
            )"""
        )
        cur.execute(
            """CREATE TABLE IF NOT EXISTS review_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                knowledge_id INTEGER NOT NULL,
                review_date DATE NOT NULL,
                scheduled_date DATE,
                original_due_date DATE,
                score INTEGER NOT NULL,
                previous_score INTEGER,
                elapsed_days INTEGER DEFAULT 0,
                predicted_r REAL DEFAULT 0,
                half_life_before REAL DEFAULT 3.0,
                half_life_after REAL DEFAULT 3.0,
                subject TEXT,
                importance INTEGER DEFAULT 3,
                status TEXT DEFAULT 'done'
            )"""
        )
        cur.execute(
            """CREATE TABLE IF NOT EXISTS leave_days (
                leave_date DATE PRIMARY KEY,
                reason TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='friends'")
        if cur.fetchone():
            cur.execute("PRAGMA table_info(friends)")
            cols = [c[1] for c in cur.fetchall()]
            if "id" not in cols:
                cur.execute("DROP TABLE friends")
        cur.execute(
            """CREATE TABLE IF NOT EXISTS friends (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ip_code TEXT UNIQUE,
                remark TEXT
            )"""
        )
        cur.execute(
            """CREATE TABLE IF NOT EXISTS doc_parse_cache (
                doc_path TEXT PRIMARY KEY,
                fingerprint TEXT NOT NULL,
                parsed_at TEXT NOT NULL,
                full_text TEXT NOT NULL,
                summary_text TEXT NOT NULL
            )"""
        )
        cur.execute(
            """CREATE TABLE IF NOT EXISTS image_parse_cache (
                image_hash TEXT NOT NULL,
                engine_name TEXT NOT NULL,
                model_name TEXT NOT NULL,
                parsed_at TEXT NOT NULL,
                parsed_text TEXT NOT NULL,
                PRIMARY KEY (image_hash, engine_name, model_name)
            )"""
        )
        cur.execute(
            """CREATE TABLE IF NOT EXISTS question_bank (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_type TEXT DEFAULT 'manual',
                university TEXT DEFAULT 'unknown',
                faculty TEXT DEFAULT '',
                question_id TEXT DEFAULT '',
                source_url TEXT DEFAULT '',
                source_confidence REAL DEFAULT 0.5,
                language TEXT DEFAULT 'unknown',
                content TEXT NOT NULL,
                answer_or_solution TEXT DEFAULT '',
                answer_status TEXT DEFAULT 'missing',
                content_confidence REAL DEFAULT 0.8,
                subject TEXT NOT NULL,
                question_type TEXT DEFAULT 'comprehensive',
                difficulty INTEGER DEFAULT 3,
                exam_value INTEGER DEFAULT 3,
                is_valid_question INTEGER DEFAULT 1,
                ambiguity_notes TEXT DEFAULT '',
                needs_human_review INTEGER DEFAULT 0,
                parent_question_id INTEGER DEFAULT NULL,
                raw_json TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        cur.execute(
            """CREATE TABLE IF NOT EXISTS question_concepts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question_id INTEGER NOT NULL,
                concept TEXT NOT NULL,
                role TEXT DEFAULT 'main',
                weight REAL DEFAULT 0.6,
                evidence TEXT DEFAULT '',
                local_knowledge_id INTEGER DEFAULT NULL,
                FOREIGN KEY(question_id) REFERENCES question_bank(id) ON DELETE CASCADE
            )"""
        )
        cur.execute(
            """CREATE TABLE IF NOT EXISTS question_profile_tags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question_id INTEGER NOT NULL,
                tag_group TEXT NOT NULL,
                tag TEXT NOT NULL,
                FOREIGN KEY(question_id) REFERENCES question_bank(id) ON DELETE CASCADE
            )"""
        )
        cur.execute(
            """CREATE TABLE IF NOT EXISTS question_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question_id INTEGER NOT NULL,
                feedback_type TEXT NOT NULL,
                comment TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(question_id) REFERENCES question_bank(id) ON DELETE CASCADE
            )"""
        )
        cur.execute(
            """CREATE TABLE IF NOT EXISTS concept_relations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                engine_name TEXT NOT NULL DEFAULT 'default',
                subject TEXT NOT NULL,
                base_concept TEXT NOT NULL,
                related_concept TEXT NOT NULL,
                relation_group TEXT NOT NULL,
                rank INTEGER DEFAULT 0,
                score REAL DEFAULT 0.0,
                reason TEXT DEFAULT '',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(engine_name, subject, base_concept, related_concept, relation_group)
            )"""
        )
        cur.execute(
            """CREATE TABLE IF NOT EXISTS concept_method_relations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                engine_name TEXT NOT NULL DEFAULT 'default',
                subject TEXT NOT NULL,
                base_concept TEXT NOT NULL,
                method_tag TEXT NOT NULL,
                relation_group TEXT NOT NULL,
                rank INTEGER DEFAULT 0,
                score REAL DEFAULT 0.0,
                reason TEXT DEFAULT '',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(engine_name, subject, base_concept, method_tag, relation_group)
            )"""
        )
        cur.execute(
            """CREATE TABLE IF NOT EXISTS generation_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                engine_name TEXT NOT NULL DEFAULT 'default',
                subject TEXT NOT NULL,
                base_concept TEXT NOT NULL,
                related_concept TEXT DEFAULT '',
                method_tag TEXT DEFAULT '',
                relation_group TEXT DEFAULT '',
                question_type TEXT DEFAULT '',
                difficulty INTEGER DEFAULT 3,
                source_question_id INTEGER DEFAULT NULL,
                generated_path TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        cur.execute(
            """CREATE TABLE IF NOT EXISTS concept_legal_tags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                engine_name TEXT NOT NULL DEFAULT 'default',
                subject TEXT NOT NULL,
                concept TEXT NOT NULL,
                tag_group TEXT NOT NULL,
                tag TEXT NOT NULL,
                confidence REAL DEFAULT 0.6,
                reason TEXT DEFAULT '',
                source TEXT DEFAULT 'ai_init',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(engine_name, subject, concept, tag_group, tag)
            )"""
        )
        self._migrate_engine_relation_tables(cur)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_question_subject ON question_bank(subject)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_question_university ON question_bank(university)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_question_source ON question_bank(source_type)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_question_concept ON question_concepts(concept)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_concept_rel_base ON concept_relations(engine_name, subject, base_concept)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_method_rel_base ON concept_method_relations(engine_name, subject, base_concept)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_generation_usage ON generation_usage(engine_name, subject, base_concept, related_concept, method_tag)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_concept_legal_tags ON concept_legal_tags(engine_name, subject, concept, tag_group)")
        try:
            cur.execute(
                """CREATE VIRTUAL TABLE IF NOT EXISTS question_bank_fts
                   USING fts5(content, subject, university, concepts, content='')"""
            )
        except sqlite3.OperationalError:
            pass
        cur.execute("PRAGMA table_info(knowledge)")
        cols = [c[1] for c in cur.fetchall()]
        if "mastery" not in cols:
            cur.execute("ALTER TABLE knowledge ADD COLUMN mastery INTEGER DEFAULT 2")
        if "reflection" not in cols:
            cur.execute("ALTER TABLE knowledge ADD COLUMN reflection TEXT DEFAULT ''")
        if "tag" not in cols:
            cur.execute("ALTER TABLE knowledge ADD COLUMN tag TEXT DEFAULT '未分类'")
        if "importance" not in cols:
            cur.execute("ALTER TABLE knowledge ADD COLUMN importance INTEGER DEFAULT 3")
        if "estimated_minutes" not in cols:
            cur.execute("ALTER TABLE knowledge ADD COLUMN estimated_minutes INTEGER DEFAULT 0")
        if "wrong_count" not in cols:
            cur.execute("ALTER TABLE knowledge ADD COLUMN wrong_count INTEGER DEFAULT 0")
        if "low_score_streak" not in cols:
            cur.execute("ALTER TABLE knowledge ADD COLUMN low_score_streak INTEGER DEFAULT 0")
        if "relearn_flag" not in cols:
            cur.execute("ALTER TABLE knowledge ADD COLUMN relearn_flag INTEGER DEFAULT 0")
        if "last_review_date" not in cols:
            cur.execute("ALTER TABLE knowledge ADD COLUMN last_review_date DATE DEFAULT NULL")
        if "half_life" not in cols:
            cur.execute("ALTER TABLE knowledge ADD COLUMN half_life REAL DEFAULT 3.0")
        if "difficulty" not in cols:
            cur.execute("ALTER TABLE knowledge ADD COLUMN difficulty REAL DEFAULT 0.5")
        if "last_score" not in cols:
            cur.execute("ALTER TABLE knowledge ADD COLUMN last_score INTEGER DEFAULT NULL")
        defaults = {
            "exam_date": "",
            "daily_minutes": "60",
            "daily_max_items": "25",
            "preview_days": "3",
            "max_overdue_ratio": "0.65",
            "max_tag_ratio": "0.65",
            "max_relearn_ratio": "0.30",
            "default_importance": "3",
            "target_retrievability": "0.85",
            "max_backlog_ratio": "0.40",
        }
        for key, value in defaults.items():
            cur.execute("INSERT OR IGNORE INTO app_settings (key, value) VALUES (?, ?)", (key, value))
        self.conn.commit()

    def _migrate_engine_relation_tables(self, cur: sqlite3.Cursor) -> None:
        def columns(table: str) -> list[str]:
            cur.execute(f"PRAGMA table_info({table})")
            return [str(row[1]) for row in cur.fetchall()]

        concept_cols = columns("concept_relations")
        if concept_cols and "engine_name" not in concept_cols:
            cur.execute("ALTER TABLE concept_relations RENAME TO concept_relations_old")
            cur.execute(
                """CREATE TABLE concept_relations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    engine_name TEXT NOT NULL DEFAULT 'default',
                    subject TEXT NOT NULL,
                    base_concept TEXT NOT NULL,
                    related_concept TEXT NOT NULL,
                    relation_group TEXT NOT NULL,
                    rank INTEGER DEFAULT 0,
                    score REAL DEFAULT 0.0,
                    reason TEXT DEFAULT '',
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(engine_name, subject, base_concept, related_concept, relation_group)
                )"""
            )
            cur.execute(
                """INSERT OR IGNORE INTO concept_relations
                   (id, engine_name, subject, base_concept, related_concept, relation_group, rank, score, reason, updated_at)
                   SELECT id, 'default', subject, base_concept, related_concept, relation_group, rank, score, reason, updated_at
                   FROM concept_relations_old"""
            )
            cur.execute("DROP TABLE concept_relations_old")

        method_cols = columns("concept_method_relations")
        if method_cols and "engine_name" not in method_cols:
            cur.execute("ALTER TABLE concept_method_relations RENAME TO concept_method_relations_old")
            cur.execute(
                """CREATE TABLE concept_method_relations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    engine_name TEXT NOT NULL DEFAULT 'default',
                    subject TEXT NOT NULL,
                    base_concept TEXT NOT NULL,
                    method_tag TEXT NOT NULL,
                    relation_group TEXT NOT NULL,
                    rank INTEGER DEFAULT 0,
                    score REAL DEFAULT 0.0,
                    reason TEXT DEFAULT '',
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(engine_name, subject, base_concept, method_tag, relation_group)
                )"""
            )
            cur.execute(
                """INSERT OR IGNORE INTO concept_method_relations
                   (id, engine_name, subject, base_concept, method_tag, relation_group, rank, score, reason, updated_at)
                   SELECT id, 'default', subject, base_concept, method_tag, relation_group, rank, score, reason, updated_at
                   FROM concept_method_relations_old"""
            )
            cur.execute("DROP TABLE concept_method_relations_old")

        usage_cols = columns("generation_usage")
        if usage_cols and "engine_name" not in usage_cols:
            cur.execute("ALTER TABLE generation_usage ADD COLUMN engine_name TEXT NOT NULL DEFAULT 'default'")

    def add_knowledge(self, content: str, reflection: str, mastery: int, tag: str = "未分类", importance: int | None = None) -> int:
        today = date.today().isoformat()
        next_r = (date.today() + timedelta(days=1)).isoformat()
        if importance is None:
            importance = self.get_review_settings().default_importance
        cur = self.conn.cursor()
        cur.execute(
            """INSERT INTO knowledge
               (content, reflection, mastery, tag, importance, date_learned, next_review_date)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (content, reflection, mastery, tag, importance, today, next_r),
        )
        cur.execute("INSERT OR IGNORE INTO subject_weights (tag, weight) VALUES (?, 3)", (tag,))
        self.conn.commit()
        return int(cur.lastrowid)

    def update_review(self, k_id: int, score_1_to_6: int, reps: int, interval: int, efactor: float) -> None:
        score_1_to_6 = max(1, min(6, int(score_1_to_6)))
        interval = max(1, int(interval or 1))
        efactor = float(efactor or 2.5)
        cur = self.conn.cursor()
        cur.execute(
            """SELECT half_life, last_review_date, last_score, tag, importance, low_score_streak
               FROM knowledge WHERE id=?""",
            (k_id,),
        )
        row = cur.fetchone()
        half_life_before = float(row[0] or 3.0) if row else 3.0
        last_review_date = row[1] if row else None
        previous_score = row[2] if row else None
        tag = row[3] if row else ""
        importance = int(row[4] or 3) if row else 3
        low_streak = int(row[5] or 0) if row else 0
        if last_review_date:
            try:
                elapsed_days = max(0, (date.today() - date.fromisoformat(last_review_date[:10])).days)
            except ValueError:
                elapsed_days = interval
        else:
            elapsed_days = interval
        predicted_r = retrievability_after(elapsed_days, half_life_before)

        if score_1_to_6 <= 2:
            new_reps, new_int = 0, 1
        elif score_1_to_6 == 3:
            new_reps, new_int = reps + 1, max(2, round(interval * 1.2))
        elif score_1_to_6 == 4:
            new_reps, new_int = reps + 1, max(3, round(interval * 1.6))
        elif score_1_to_6 == 5:
            new_reps, new_int = reps + 1, max(5, round(interval * 2.2))
        else:
            new_reps, new_int = reps + 1, max(7, round(interval * 3.0))
        new_int = min(new_int, 90)
        q = score_1_to_6 - 1
        new_efactor = max(1.3, efactor + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)))
        if score_1_to_6 <= 2:
            low_streak += 1
        elif score_1_to_6 >= 4:
            low_streak = 0
        relearn_flag = 1 if low_streak >= 2 else 0
        actual_recall = score_to_recall(score_1_to_6)
        prediction_error = actual_recall - predicted_r
        score_prior = {
            1: -0.32,
            2: -0.24,
            3: -0.08,
            4: 0.03,
            5: 0.10,
            6: 0.16,
        }[score_1_to_6]
        learning_rate = 0.75
        log_h = log(max(0.5, half_life_before))
        log_h_after = log_h + learning_rate * prediction_error + score_prior
        half_life_after = max(0.5, min(120.0, exp(log_h_after)))
        adaptive_interval = max(1, round(half_life_after * 0.85))
        if score_1_to_6 >= 4:
            new_int = max(new_int, adaptive_interval)
        else:
            new_int = min(new_int, adaptive_interval)
        new_int = min(new_int, 90)
        next_d = (date.today() + timedelta(days=new_int)).isoformat()
        cur.execute(
            """SELECT original_due_date, scheduled_date FROM review_plan
               WHERE knowledge_id=? AND status='pending'""",
            (k_id,),
        )
        plan_row = cur.fetchone()
        original_due_date = plan_row[0] if plan_row else None
        scheduled_date = plan_row[1] if plan_row else date.today().isoformat()
        cur.execute(
            """INSERT INTO review_history
               (knowledge_id, review_date, scheduled_date, original_due_date, score,
                previous_score, elapsed_days, predicted_r, half_life_before,
                half_life_after, subject, importance)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                k_id,
                date.today().isoformat(),
                scheduled_date,
                original_due_date,
                score_1_to_6,
                previous_score,
                elapsed_days,
                predicted_r,
                half_life_before,
                half_life_after,
                tag,
                importance,
            ),
        )
        cur.execute(
            """UPDATE knowledge
               SET next_review_date=?, reps=?, interval=?, efactor=?, mastery=?,
                   last_review_date=?, low_score_streak=?, relearn_flag=?,
                   half_life=?, last_score=?
               WHERE id=?""",
            (
                next_d,
                new_reps,
                new_int,
                new_efactor,
                score_1_to_6,
                date.today().isoformat(),
                low_streak,
                relearn_flag,
                half_life_after,
                score_1_to_6,
                k_id,
            ),
        )
        self.conn.commit()

    def edit_knowledge(self, k_id: int, reflection: str, mastery: int, next_date: str, tag: str, importance: int | None = None, estimated_minutes: int | None = None) -> None:
        if importance is None and estimated_minutes is None:
            self.conn.execute(
                "UPDATE knowledge SET reflection=?, mastery=?, next_review_date=?, tag=? WHERE id=?",
                (reflection, mastery, next_date, tag, k_id),
            )
        else:
            if importance is None:
                importance = self.get_review_settings().default_importance
            if estimated_minutes is None:
                estimated_minutes = 0
            self.conn.execute(
                """UPDATE knowledge SET reflection=?, mastery=?, next_review_date=?, tag=?,
                   importance=?, estimated_minutes=? WHERE id=?""",
                (reflection, mastery, next_date, tag, importance, estimated_minutes, k_id),
            )
        self.conn.execute(
            "INSERT OR IGNORE INTO subject_weights (tag, weight) VALUES (?, 3)",
            (tag,),
        )
        self.conn.commit()

    def delete_knowledge(self, ids_list: Iterable[int]) -> None:
        ids = list(ids_list)
        if not ids:
            return
        placeholders = ",".join(["?"] * len(ids))
        self.conn.execute(f"DELETE FROM knowledge WHERE id IN ({placeholders})", ids)
        self.conn.commit()

    def split_logic(self, old_id: int, new_contents: list[str]) -> list[int]:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT date_learned, reps, interval, efactor, mastery, reflection, tag FROM knowledge WHERE id=?",
            (old_id,),
        )
        data = cur.fetchone()
        if not data:
            return []
        new_ids = []
        for content in new_contents:
            cur.execute(
                """INSERT INTO knowledge
                   (content, date_learned, next_review_date, reps, interval, efactor, mastery, reflection, tag, parent_id, importance, estimated_minutes)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (content, data[0], date.today().isoformat(), data[1], data[2], data[3], data[4], data[5], data[6], old_id, 3, 0),
            )
            new_ids.append(int(cur.lastrowid))
        cur.execute("DELETE FROM knowledge WHERE id=?", (old_id,))
        self.conn.commit()
        return new_ids

    def merge_logic(self, ids_list: list[int], new_content: str, new_mastery: int, new_reflection: str, new_tag: str):
        if len(ids_list) < 2:
            raise ValueError("合并至少需要两个知识点")
        placeholders = ",".join(["?"] * len(ids_list))
        cur = self.conn.cursor()
        cur.execute(
            f"SELECT MIN(date_learned), AVG(reps), AVG(interval), AVG(efactor) FROM knowledge WHERE id IN ({placeholders})",
            ids_list,
        )
        merged = cur.fetchone()
        cur.execute(
            """INSERT INTO knowledge
               (content, date_learned, next_review_date, reps, interval, efactor, mastery, reflection, tag, importance)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (new_content, merged[0], date.today().isoformat(), int(merged[1] or 0), int(merged[2] or 0), merged[3] or 2.5, new_mastery, new_reflection, new_tag, 3),
        )
        new_id = int(cur.lastrowid)
        cur.execute(f"SELECT id, content FROM knowledge WHERE id IN ({placeholders})", ids_list)
        old_items = cur.fetchall()
        cur.execute(f"DELETE FROM knowledge WHERE id IN ({placeholders})", ids_list)
        self.conn.commit()
        return new_id, old_items

    def get_all_knowledge(self, filter_tag: str | None = None):
        cur = self.conn.cursor()
        if filter_tag and filter_tag != "全部分类":
            cur.execute(
                """SELECT id, content, tag, reflection, date_learned, next_review_date, mastery, importance, estimated_minutes
                   FROM knowledge WHERE tag = ? ORDER BY date_learned DESC, id DESC""",
                (filter_tag,),
            )
        else:
            cur.execute(
                """SELECT id, content, tag, reflection, date_learned, next_review_date, mastery, importance, estimated_minutes
                   FROM knowledge ORDER BY date_learned DESC, id DESC"""
            )
        return cur.fetchall()

    def search_knowledge(self, keyword: str):
        cur = self.conn.cursor()
        kw = f"%{keyword}%"
        cur.execute(
            """SELECT id, content, tag, reflection, date_learned, next_review_date, mastery, importance, estimated_minutes
               FROM knowledge WHERE content LIKE ? OR reflection LIKE ? OR tag LIKE ?
               ORDER BY date_learned DESC, id DESC""",
            (kw, kw, kw),
        )
        return cur.fetchall()

    def get_all_tags(self) -> list[str]:
        cur = self.conn.cursor()
        cur.execute("SELECT DISTINCT tag FROM knowledge ORDER BY tag")
        return [r[0] for r in cur.fetchall() if r[0]]

    def get_todays_tasks(self):
        self.ensure_balanced_schedule(days=ROLLING_SCHEDULE_DAYS)
        plan = self.get_scheduled_plan_for_date(date.today().isoformat())
        return [
            (r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[14], r[15], round(r[16], 1), r[18], r[19], r[20], r[21])
            for r in plan
        ]

    def get_review_candidates(self):
        cur = self.conn.cursor()
        cur.execute(
            """SELECT id, content, reps, interval, efactor, mastery, reflection, tag,
                      next_review_date, importance, estimated_minutes, wrong_count,
                      low_score_streak, relearn_flag, half_life, difficulty, last_score,
                      last_review_date
               FROM knowledge"""
        )
        return cur.fetchall()

    def get_smart_review_plan(self, today: date | None = None):
        return build_daily_plan(
            self.get_review_candidates(),
            self.get_review_settings(),
            self.get_subject_weights(),
            today=today,
        )

    def ensure_balanced_schedule(self, days: int = ROLLING_SCHEDULE_DAYS, force: bool = False) -> None:
        today = date.today()
        days = max(1, int(days or ROLLING_SCHEDULE_DAYS))
        end_s = (today + timedelta(days=days - 1)).isoformat()
        cur = self.conn.cursor()
        cur.execute(
            """SELECT COUNT(*), COALESCE(MAX(scheduled_date), '')
               FROM review_plan
               WHERE scheduled_date>=? AND status='pending'""",
            (today.isoformat(),),
        )
        count, max_day = cur.fetchone()
        if count and str(max_day) >= end_s and not force:
            return
        self.rebuild_balanced_schedule(days=days)

    def rebuild_balanced_schedule(self, days: int = ROLLING_SCHEDULE_DAYS) -> None:
        today = date.today()
        days = max(1, int(days or ROLLING_SCHEDULE_DAYS))
        start_s = today.isoformat()
        end_s = (today + timedelta(days=max(1, days) - 1)).isoformat()
        adaptive = self.get_adaptive_context(today=today)
        candidates, _meta = build_balanced_schedule(
            self.get_review_candidates(),
            adaptive.settings,
            adaptive.subject_weights,
            start=today,
            days=days,
        )
        cur = self.conn.cursor()
        cur.execute(
            "SELECT leave_date FROM leave_days WHERE leave_date BETWEEN ? AND ?",
            (start_s, end_s),
        )
        leave_dates = {r[0] for r in cur.fetchall()}
        if leave_dates:
            for c in candidates:
                scheduled = (c.scheduled_date or today).isoformat()
                if scheduled not in leave_dates:
                    continue
                current_offset = max(0, ((c.scheduled_date or today) - today).days)
                for offset in range(current_offset + 1, max(1, days)):
                    candidate_day = today + timedelta(days=offset)
                    if candidate_day.isoformat() not in leave_dates:
                        c.scheduled_date = candidate_day
                        c.reason = f"{c.reason}；避开请假日"
                        break
        cur.execute(
            "DELETE FROM review_plan WHERE scheduled_date BETWEEN ? AND ? AND status='pending'",
            (start_s, end_s),
        )
        for c in candidates:
            due = (c.due_date or today).isoformat()
            scheduled = (c.scheduled_date or today).isoformat()
            cur.execute(
                """INSERT OR REPLACE INTO review_plan
                   (knowledge_id, original_due_date, scheduled_date, reason, risk_score,
                    priority_score, estimated_minutes, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'pending')""",
                (c.row[0], due, scheduled, c.reason, c.deferral_risk, c.score, c.estimated_minutes),
            )
        self.conn.commit()

    def get_adaptive_context(self, today: date | None = None):
        today = today or date.today()
        cur = self.conn.cursor()
        start_7 = (today - timedelta(days=6)).isoformat()
        cur.execute(
            """SELECT review_date, COUNT(*)
               FROM review_history
               WHERE review_date >= ?
               GROUP BY review_date""",
            (start_7,),
        )
        daily_history = cur.fetchall()
        cur.execute(
            """SELECT review_date, subject, AVG(score), COUNT(*)
               FROM review_history
               WHERE review_date >= ?
               GROUP BY review_date, subject""",
            (start_7,),
        )
        subject_history = cur.fetchall()
        engine = AdaptiveEngine(
            self.get_review_settings(),
            self.get_subject_weights(),
            self.get_review_candidates(),
            daily_history=daily_history,
            subject_history=subject_history,
            today=today,
        )
        return engine.build_context()

    def scheduled_counts(self, days: int = ROLLING_SCHEDULE_DAYS):
        days = max(1, int(days or ROLLING_SCHEDULE_DAYS))
        self.ensure_balanced_schedule(days=days)
        cur = self.conn.cursor()
        cur.execute(
            """SELECT scheduled_date, COUNT(*)
               FROM review_plan
               WHERE status='pending' AND scheduled_date BETWEEN ? AND ?
               GROUP BY scheduled_date
               ORDER BY scheduled_date""",
            (date.today().isoformat(), (date.today() + timedelta(days=days - 1)).isoformat()),
        )
        counts = {row[0]: int(row[1] or 0) for row in cur.fetchall()}
        return [
            ((date.today() + timedelta(days=offset)).isoformat(), counts.get((date.today() + timedelta(days=offset)).isoformat(), 0))
            for offset in range(days)
        ]

    def get_scheduled_plan_for_date(self, scheduled_date: str):
        cur = self.conn.cursor()
        cur.execute(
            """SELECT k.id, k.content, k.reps, k.interval, k.efactor, k.mastery, k.reflection,
                      k.tag, k.next_review_date, k.importance, k.estimated_minutes,
                      k.wrong_count, k.low_score_streak, k.relearn_flag,
                      p.reason, p.estimated_minutes, p.priority_score, p.original_due_date,
                      COALESCE(h.review_count, 0) AS review_count,
                      k.last_score, k.last_review_date, k.half_life
               FROM review_plan p
               JOIN knowledge k ON k.id = p.knowledge_id
               LEFT JOIN (
                   SELECT knowledge_id, COUNT(*) AS review_count
                   FROM review_history
                   GROUP BY knowledge_id
               ) h ON h.knowledge_id = k.id
               WHERE p.scheduled_date=? AND p.status='pending'
               ORDER BY p.priority_score DESC, k.mastery ASC""",
            (scheduled_date,),
        )
        return cur.fetchall()

    def mark_plan_done(self, knowledge_id: int) -> None:
        self.conn.execute("UPDATE review_plan SET status='done' WHERE knowledge_id=?", (knowledge_id,))
        self.conn.commit()

    def get_review_history(self, limit: int = 120):
        cur = self.conn.cursor()
        cur.execute(
            """SELECT h.review_date, k.content, h.subject, h.score, h.previous_score,
                      h.elapsed_days, ROUND(h.predicted_r, 2),
                      ROUND(h.half_life_before, 1), ROUND(h.half_life_after, 1),
                      h.scheduled_date, h.original_due_date
               FROM review_history h
               LEFT JOIN knowledge k ON k.id = h.knowledge_id
               ORDER BY h.review_date DESC, h.id DESC
               LIMIT ?""",
            (max(1, int(limit or 120)),),
        )
        return cur.fetchall()

    def get_review_history_summary(self):
        cur = self.conn.cursor()
        total = cur.execute("SELECT COUNT(*) FROM review_history").fetchone()[0] or 0
        days = cur.execute("SELECT COUNT(DISTINCT review_date) FROM review_history").fetchone()[0] or 0
        avg_score = cur.execute("SELECT AVG(score) FROM review_history").fetchone()[0] or 0
        best_day = cur.execute(
            """SELECT review_date, COUNT(*) AS c
               FROM review_history
               GROUP BY review_date
               ORDER BY c DESC, review_date DESC
               LIMIT 1"""
        ).fetchone()
        return {
            "total": int(total),
            "days": int(days),
            "avg_score": round(float(avg_score or 0), 2),
            "best_day": best_day[0] if best_day else "",
            "best_day_count": int(best_day[1]) if best_day else 0,
        }

    def import_question_json(self, json_path: str | Path, default_subject: str = "") -> ImportReport:
        report = ImportReport(messages=[])
        try:
            items = load_json_questions(json_path)
        except Exception as exc:
            report.skipped += 1
            report.add(f"读取 JSON 失败：{exc}")
            return report
        for idx, item in enumerate(items, start=1):
            normalized, repaired, error = normalize_question(item, default_subject=default_subject)
            if error or not normalized:
                report.skipped += 1
                report.add(f"第 {idx} 题跳过：{error}")
                continue
            try:
                self.add_question(normalized)
                report.imported += 1
                if repaired:
                    report.repaired += 1
            except Exception as exc:
                report.skipped += 1
                report.add(f"第 {idx} 题入库失败：{exc}")
        return report

    def add_question(self, q: dict) -> int:
        source = q["source_metadata"]
        text = q["extracted_text"]
        surface = q["surface_tags"]
        quality = q["quality_control"]
        cur = self.conn.cursor()
        cur.execute(
            """INSERT INTO question_bank
               (source_type, university, faculty, question_id, source_url, source_confidence,
                language, content, answer_or_solution, answer_status, content_confidence,
                subject, question_type, difficulty, exam_value, is_valid_question,
                ambiguity_notes, needs_human_review, raw_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                source["source_type"],
                source["university"],
                source["faculty"],
                source["question_id"],
                source["source_url"],
                source["source_confidence"],
                text["language"],
                text["content"],
                text.get("answer_or_solution") or "",
                text["answer_status"],
                text["content_confidence"],
                surface["subject"],
                surface["question_type"],
                surface["difficulty"],
                surface["exam_value"],
                1 if quality["is_valid_question"] else 0,
                quality["ambiguity_notes"],
                1 if quality["needs_human_review"] else 0,
                json.dumps(q.get("raw_json", q), ensure_ascii=False),
            ),
        )
        qid = int(cur.lastrowid)
        concepts = []
        for link in q["concept_links"]:
            concept = str(link["concept"]).strip()
            concepts.append(concept)
            cur.execute(
                """INSERT INTO question_concepts
                   (question_id, concept, role, weight, evidence)
                   VALUES (?, ?, ?, ?, ?)""",
                (qid, concept, link["role"], link["weight"], link["evidence"]),
            )
        for group, tags in q["profile_tags"].items():
            for tag in tags:
                cur.execute(
                    "INSERT INTO question_profile_tags (question_id, tag_group, tag) VALUES (?, ?, ?)",
                    (qid, group, str(tag)),
                )
        try:
            cur.execute(
                "INSERT INTO question_bank_fts (rowid, content, subject, university, concepts) VALUES (?, ?, ?, ?, ?)",
                (qid, text["content"], surface["subject"], source["university"], " ".join(concepts)),
            )
        except sqlite3.OperationalError:
            pass
        self.conn.commit()
        return qid

    def question_subjects(self) -> list[str]:
        cur = self.conn.cursor()
        cur.execute("SELECT DISTINCT subject FROM question_bank ORDER BY subject")
        return [r[0] for r in cur.fetchall() if r[0]]

    def question_universities(self, subject: str | None = None) -> list[str]:
        cur = self.conn.cursor()
        if subject and subject != "全部学科":
            cur.execute("SELECT DISTINCT university FROM question_bank WHERE subject=? ORDER BY university", (subject,))
        else:
            cur.execute("SELECT DISTINCT university FROM question_bank ORDER BY university")
        return [r[0] for r in cur.fetchall() if r[0]]

    def question_concept_names(self, subject: str | None = None) -> list[str]:
        cur = self.conn.cursor()
        if subject and subject != "全部学科":
            cur.execute(
                """SELECT DISTINCT c.concept
                   FROM question_concepts c JOIN question_bank q ON q.id=c.question_id
                   WHERE q.subject=? ORDER BY c.concept""",
                (subject,),
            )
        else:
            cur.execute("SELECT DISTINCT concept FROM question_concepts ORDER BY concept")
        return [r[0] for r in cur.fetchall() if r[0]]

    def search_questions(
        self,
        subject: str = "全部学科",
        university: str = "全部学校",
        concept: str = "全部概念",
        source_type: str = "全部来源",
        keyword: str = "",
        protect_real: bool = False,
        limit: int = 300,
    ):
        sql = (
            """SELECT q.id, q.subject, q.university, q.source_type, q.question_type,
                      q.difficulty, q.exam_value, q.content,
                      COALESCE(GROUP_CONCAT(DISTINCT c.concept), '') AS concepts
               FROM question_bank q
               LEFT JOIN question_concepts c ON c.question_id=q.id
               WHERE q.is_valid_question=1"""
        )
        params: list[object] = []
        if subject and subject != "全部学科":
            sql += " AND q.subject=?"
            params.append(subject)
        if university and university != "全部学校":
            sql += " AND q.university=?"
            params.append(university)
        if source_type and source_type != "全部来源":
            sql += " AND q.source_type=?"
            params.append(source_type)
        if protect_real:
            sql += " AND q.source_type!='real_exam'"
        if keyword:
            like = f"%{keyword}%"
            sql += " AND (q.content LIKE ? OR q.question_type LIKE ? OR q.university LIKE ? OR c.concept LIKE ?)"
            params.extend([like, like, like, like])
        if concept and concept != "全部概念":
            sql += " AND EXISTS (SELECT 1 FROM question_concepts cc WHERE cc.question_id=q.id AND cc.concept LIKE ?)"
            params.append(f"%{concept}%")
        sql += " GROUP BY q.id ORDER BY q.exam_value DESC, q.difficulty DESC, q.created_at DESC LIMIT ?"
        params.append(max(1, int(limit or 300)))
        cur = self.conn.cursor()
        cur.execute(sql, params)
        return cur.fetchall()

    def get_question(self, question_id: int):
        cur = self.conn.cursor()
        cur.execute(
            """SELECT id, source_type, university, faculty, question_id, source_url,
                      source_confidence, language, content, answer_or_solution,
                      answer_status, subject, question_type, difficulty, exam_value,
                      parent_question_id
               FROM question_bank WHERE id=?""",
            (question_id,),
        )
        row = cur.fetchone()
        if not row:
            return None
        cur.execute("SELECT concept, role, weight, evidence FROM question_concepts WHERE question_id=? ORDER BY weight DESC", (question_id,))
        concepts = cur.fetchall()
        cur.execute("SELECT tag_group, tag FROM question_profile_tags WHERE question_id=? ORDER BY tag_group, tag", (question_id,))
        tags = cur.fetchall()
        return {"row": row, "concepts": concepts, "tags": tags}

    def add_question_feedback(self, question_id: int, feedback_type: str, comment: str = "") -> None:
        self.conn.execute(
            "INSERT INTO question_feedback (question_id, feedback_type, comment) VALUES (?, ?, ?)",
            (question_id, feedback_type, comment),
        )
        self.conn.commit()

    def question_profile_summary(self, subject: str = "全部学科", concept: str = "全部概念", university: str = "全部学校") -> dict[str, object]:
        questions = self.search_questions(subject=subject, concept=concept, university=university, limit=10000)
        ids = [int(q[0]) for q in questions]
        if not ids:
            return {"count": 0, "avg_difficulty": 0, "avg_value": 0, "types": [], "tags": [], "concepts": []}
        placeholders = ",".join(["?"] * len(ids))
        cur = self.conn.cursor()
        avg_difficulty = sum(float(q[5] or 0) for q in questions) / len(questions)
        avg_value = sum(float(q[6] or 0) for q in questions) / len(questions)
        cur.execute(
            f"SELECT question_type, COUNT(*) FROM question_bank WHERE id IN ({placeholders}) GROUP BY question_type ORDER BY COUNT(*) DESC",
            ids,
        )
        types = cur.fetchall()
        cur.execute(
            f"SELECT tag, COUNT(*) FROM question_profile_tags WHERE question_id IN ({placeholders}) GROUP BY tag ORDER BY COUNT(*) DESC LIMIT 12",
            ids,
        )
        tags = cur.fetchall()
        cur.execute(
            f"SELECT concept, COUNT(*) FROM question_concepts WHERE question_id IN ({placeholders}) GROUP BY concept ORDER BY COUNT(*) DESC LIMIT 12",
            ids,
        )
        concepts = cur.fetchall()
        return {
            "count": len(ids),
            "avg_difficulty": round(avg_difficulty, 2),
            "avg_value": round(avg_value, 2),
            "types": types,
            "tags": tags,
            "concepts": concepts,
        }

    def question_method_tags(self, subject: str | None = None) -> list[str]:
        sql = (
            """SELECT DISTINCT t.tag
               FROM question_profile_tags t
               JOIN question_bank q ON q.id=t.question_id
               WHERE t.tag_group IN ('tricks','reasoning_patterns','difficulty_drivers','variation_axes')"""
        )
        params: list[object] = []
        if subject and subject != "全部学科":
            sql += " AND q.subject=?"
            params.append(subject)
        sql += " ORDER BY t.tag"
        cur = self.conn.cursor()
        cur.execute(sql, params)
        return [r[0] for r in cur.fetchall() if r[0]]

    def question_style_sources(self, subject: str | None = None) -> list[str]:
        cur = self.conn.cursor()
        if subject and subject != "全部学科":
            cur.execute(
                """SELECT DISTINCT university
                   FROM question_bank
                   WHERE subject=? AND university IS NOT NULL AND university!=''
                   ORDER BY university""",
                (subject,),
            )
        else:
            cur.execute(
                """SELECT DISTINCT university
                   FROM question_bank
                   WHERE university IS NOT NULL AND university!=''
                   ORDER BY university"""
            )
        return [r[0] for r in cur.fetchall() if r[0]]

    def style_feature_pool(self, subject: str, university: str = "", limit: int | None = None) -> list[tuple[str, int]]:
        sql = (
            """SELECT t.tag, COUNT(*) AS n
               FROM question_profile_tags t
               JOIN question_bank q ON q.id=t.question_id
               WHERE t.tag_group='style_features'"""
        )
        params: list[object] = []
        if subject and subject != "全部学科":
            sql += " AND q.subject=?"
            params.append(subject)
        if university and university not in {"不固定风格", "自动风格", "全部学校"}:
            sql += " AND q.university=?"
            params.append(university)
        sql += " GROUP BY t.tag ORDER BY n DESC, t.tag"
        if limit:
            sql += f" LIMIT {int(limit)}"
        cur = self.conn.cursor()
        cur.execute(sql, params)
        return cur.fetchall()

    def profile_tag_pool(
        self,
        subject: str,
        concept: str = "",
        tag_groups: Iterable[str] | None = None,
        limit: int | None = None,
    ) -> list[tuple[str, str, int]]:
        groups = list(tag_groups or ["tricks", "reasoning_patterns", "difficulty_drivers", "variation_axes"])
        placeholders = ",".join(["?"] * len(groups))
        sql = (
            f"""SELECT t.tag_group, t.tag, COUNT(*) AS n
                FROM question_profile_tags t
                JOIN question_bank q ON q.id=t.question_id
                WHERE t.tag_group IN ({placeholders})"""
        )
        params: list[object] = groups[:]
        if subject and subject != "全部学科":
            sql += " AND q.subject=?"
            params.append(subject)
        if concept and concept != "全部概念":
            sql += " AND EXISTS (SELECT 1 FROM question_concepts c WHERE c.question_id=q.id AND c.concept=?)"
            params.append(concept)
        sql += " GROUP BY t.tag_group, t.tag ORDER BY n DESC, t.tag_group, t.tag"
        if limit:
            sql += f" LIMIT {int(limit)}"
        cur = self.conn.cursor()
        cur.execute(sql, params)
        return [(str(r[0]), str(r[1]), int(r[2] or 0)) for r in cur.fetchall()]

    def concept_source_examples(self, subject: str, concept: str, limit: int = 3) -> list[dict[str, object]]:
        rows = self.search_questions(subject=subject, concept=concept, protect_real=False, limit=limit)
        examples: list[dict[str, object]] = []
        for row in rows[:limit]:
            examples.append(
                {
                    "id": int(row[0]),
                    "question_type": row[4],
                    "difficulty": int(row[5] or 3),
                    "exam_value": int(row[6] or 3),
                    "content": str(row[7] or "")[:1600],
                    "concepts": row[8],
                }
            )
        return examples

    def concept_legal_tag_rows(
        self,
        subject: str,
        concept: str,
        tag_groups: Iterable[str] | None = None,
        engine_name: str = "default",
        allow_fallback: bool = True,
    ) -> tuple[list[tuple[str, str, float, str, str]], str]:
        preferred = engine_name or "default"
        engines = [preferred]
        if allow_fallback:
            for fallback in ("default",):
                if fallback not in engines:
                    engines.append(fallback)
            rows = self.conn.execute(
                """SELECT DISTINCT engine_name FROM concept_legal_tags
                   WHERE subject=? AND concept=? ORDER BY engine_name""",
                (subject, concept),
            ).fetchall()
            for row in rows:
                name = str(row[0] or "default")
                if name not in engines:
                    engines.append(name)
        groups = list(tag_groups or [])
        group_sql = ""
        for current_engine in engines:
            params: list[object] = [current_engine, subject, concept]
            if groups:
                group_sql = " AND tag_group IN (" + ",".join(["?"] * len(groups)) + ")"
                params.extend(groups)
            cur = self.conn.cursor()
            cur.execute(
                f"""SELECT tag_group, tag, confidence, reason, source
                    FROM concept_legal_tags
                    WHERE engine_name=? AND subject=? AND concept=?{group_sql}
                    ORDER BY confidence DESC, tag_group, tag""",
                params,
            )
            found = cur.fetchall()
            if found:
                return [(str(r[0]), str(r[1]), float(r[2] or 0.6), str(r[3] or ""), str(r[4] or "")) for r in found], current_engine
        return [], preferred

    def save_concept_legal_tags(
        self,
        subject: str,
        concept: str,
        data: dict[str, object],
        engine_name: str = "default",
    ) -> dict[str, object]:
        engine_name = engine_name or "default"
        allowed_groups = ["tricks", "reasoning_patterns", "difficulty_drivers", "variation_axes", "style_features"]
        allowed = {(group, tag) for group, tag, _count in self.profile_tag_pool(subject, concept="", tag_groups=allowed_groups, limit=None)}
        errors: list[str] = []
        saved = 0
        cur = self.conn.cursor()
        cur.execute(
            "DELETE FROM concept_legal_tags WHERE engine_name=? AND subject=? AND concept=?",
            (engine_name, subject, concept),
        )
        for group in ("tricks", "reasoning_patterns", "difficulty_drivers", "variation_axes", "style_features"):
            raw = data.get(group, [])
            if not isinstance(raw, list):
                errors.append(f"{group} 不是数组")
                continue
            seen: set[str] = set()
            for item in raw:
                if isinstance(item, str):
                    tag, confidence, reason = item.strip(), 0.6, ""
                elif isinstance(item, dict):
                    tag = str(item.get("tag") or item.get("name") or "").strip()
                    try:
                        confidence = float(item.get("confidence", item.get("score", 0.6)))
                    except (TypeError, ValueError):
                        confidence = 0.6
                    reason = str(item.get("reason", ""))[:240]
                else:
                    continue
                if not tag or tag in seen:
                    continue
                seen.add(tag)
                if (group, tag) not in allowed:
                    errors.append(f"{group} 返回了全学科标签字典之外的标签：{tag}")
                    continue
                cur.execute(
                    """INSERT OR REPLACE INTO concept_legal_tags
                       (engine_name, subject, concept, tag_group, tag, confidence, reason, source, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, 'ai_init', CURRENT_TIMESTAMP)""",
                    (engine_name, subject, concept, group, tag, max(0.0, min(1.0, confidence)), reason),
                )
                saved += 1
        self.conn.commit()
        return {"saved": saved, "errors": errors}

    def relation_seed_profile(self, subject: str, base_concept: str) -> dict[str, object]:
        concepts = self.question_concept_names(subject)
        methods = self.question_method_tags(subject)
        summary = self.question_profile_summary(subject=subject, concept=base_concept)
        return {
            "subject": subject,
            "base_concept": base_concept,
            "candidate_concepts": [c for c in concepts if c != base_concept],
            "candidate_methods": methods,
            "local_profile": summary,
        }

    def save_concept_relation_ai_result(self, subject: str, base_concept: str, data: dict[str, object], engine_name: str = "default") -> dict[str, object]:
        engine_name = engine_name or "default"
        allowed_concepts = set(self.question_concept_names(subject))
        allowed_methods = set(self.question_method_tags(subject))
        errors: list[str] = []

        def clean_items(key: str, allowed: set[str], allow_self: bool = False) -> list[dict[str, object]]:
            raw = data.get(key, [])
            if not isinstance(raw, list):
                errors.append(f"{key} 不是数组")
                return []
            seen: set[str] = set()
            cleaned: list[dict[str, object]] = []
            for item in raw:
                if isinstance(item, str):
                    name, score, reason = item.strip(), 0.5, ""
                elif isinstance(item, dict):
                    name = str(item.get("concept") or item.get("method") or item.get("tag") or "").strip()
                    try:
                        score = float(item.get("score", 0.5))
                    except (TypeError, ValueError):
                        score = 0.5
                    reason = str(item.get("reason", ""))[:240]
                else:
                    continue
                if not name:
                    continue
                if name not in allowed:
                    errors.append(f"{key} 返回了候选列表之外的标签：{name}")
                    continue
                if not allow_self and name == base_concept:
                    errors.append(f"{key} 不应返回自身：{name}")
                    continue
                if name in seen:
                    continue
                seen.add(name)
                cleaned.append({"name": name, "score": max(0.0, min(1.0, score)), "reason": reason})
            return cleaned

        buckets = {
            "strong_related_concepts": ("concept", "strong", clean_items("strong_related_concepts", allowed_concepts)),
            "weak_related_concepts": ("concept", "weak", clean_items("weak_related_concepts", allowed_concepts)),
            "strong_methods": ("method", "strong", clean_items("strong_methods", allowed_methods, allow_self=True)),
            "weak_methods": ("method", "weak", clean_items("weak_methods", allowed_methods, allow_self=True)),
        }
        cur = self.conn.cursor()
        cur.execute("DELETE FROM concept_relations WHERE engine_name=? AND subject=? AND base_concept=?", (engine_name, subject, base_concept))
        cur.execute("DELETE FROM concept_method_relations WHERE engine_name=? AND subject=? AND base_concept=?", (engine_name, subject, base_concept))
        saved = 0
        for _key, (kind, group, items) in buckets.items():
            for rank, item in enumerate(items, start=1):
                if kind == "concept":
                    cur.execute(
                        """INSERT OR REPLACE INTO concept_relations
                           (engine_name, subject, base_concept, related_concept, relation_group, rank, score, reason, updated_at)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)""",
                        (engine_name, subject, base_concept, item["name"], group, rank, item["score"], item["reason"]),
                    )
                else:
                    cur.execute(
                        """INSERT OR REPLACE INTO concept_method_relations
                           (engine_name, subject, base_concept, method_tag, relation_group, rank, score, reason, updated_at)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)""",
                        (engine_name, subject, base_concept, item["name"], group, rank, item["score"], item["reason"]),
                    )
                saved += 1
        self.conn.commit()
        return {"saved": saved, "errors": errors}

    def get_relation_rows(self, subject: str, base_concept: str, group: str = "strong", engine_name: str = "default"):
        engine_name = engine_name or "default"
        cur = self.conn.cursor()
        cur.execute(
            """SELECT related_concept, relation_group, rank, score, reason
               FROM concept_relations
               WHERE engine_name=? AND subject=? AND base_concept=? AND relation_group=?
               ORDER BY rank ASC, score DESC""",
            (engine_name, subject, base_concept, group),
        )
        concepts = cur.fetchall()
        cur.execute(
            """SELECT method_tag, relation_group, rank, score, reason
               FROM concept_method_relations
               WHERE engine_name=? AND subject=? AND base_concept=? AND relation_group=?
               ORDER BY rank ASC, score DESC""",
            (engine_name, subject, base_concept, group),
        )
        methods = cur.fetchall()
        return concepts, methods

    def get_relation_rows_with_fallback(self, subject: str, base_concept: str, group: str = "strong", engine_name: str = "default"):
        preferred = engine_name or "default"
        candidates = [preferred]
        for fallback in ("default",):
            if fallback not in candidates:
                candidates.append(fallback)
        existing = self.conn.execute(
            """SELECT DISTINCT engine_name
               FROM concept_relations
               WHERE subject=? AND base_concept=?
               ORDER BY engine_name""",
            (subject, base_concept),
        ).fetchall()
        for row in existing:
            name = str(row[0] or "default")
            if name not in candidates:
                candidates.append(name)
        for name in candidates:
            concepts, methods = self.get_relation_rows(subject, base_concept, group, engine_name=name)
            if concepts or methods:
                return concepts, methods, name
        return [], [], preferred

    def relation_base_concepts(self, subject: str, engine_name: str = "default") -> list[str]:
        engine_name = engine_name or "default"
        rows = self.conn.execute(
            """SELECT DISTINCT base_concept
               FROM concept_relations
               WHERE engine_name=? AND subject=?
               ORDER BY base_concept""",
            (engine_name, subject),
        ).fetchall()
        return [str(row[0]) for row in rows]

    def generation_count(
        self,
        subject: str,
        base_concept: str,
        related_concept: str = "",
        method_tag: str = "",
        relation_group: str = "",
        engine_name: str = "default",
    ) -> int:
        engine_name = engine_name or "default"
        sql = "SELECT COUNT(*) FROM generation_usage WHERE engine_name=? AND subject=? AND base_concept=?"
        params: list[object] = [engine_name, subject, base_concept]
        if related_concept:
            sql += " AND related_concept=?"
            params.append(related_concept)
        if method_tag:
            sql += " AND method_tag=?"
            params.append(method_tag)
        if relation_group:
            sql += " AND relation_group=?"
            params.append(relation_group)
        return int(self.conn.execute(sql, params).fetchone()[0] or 0)

    def relation_overview(self, subject: str, base_concept: str, engine_name: str = "default") -> dict[str, object]:
        engine_name = engine_name or "default"
        overview: dict[str, object] = {"strong": {}, "weak": {}, "styles": [], "engine_name": engine_name}
        for group in ("strong", "weak"):
            concepts, methods = self.get_relation_rows(subject, base_concept, group, engine_name=engine_name)
            overview[group] = {
                "concepts": [
                    {
                        "name": row[0],
                        "rank": row[2],
                        "score": row[3],
                        "reason": row[4],
                        "usage": self.generation_count(subject, base_concept, related_concept=row[0], relation_group=group, engine_name=engine_name),
                    }
                    for row in concepts
                ],
                "methods": [
                    {
                        "name": row[0],
                        "rank": row[2],
                        "score": row[3],
                        "reason": row[4],
                        "usage": self.generation_count(subject, base_concept, method_tag=row[0], relation_group=group, engine_name=engine_name),
                    }
                    for row in methods
                ],
            }
        overview["styles"] = self.style_feature_pool(subject)
        return overview

    def manual_training_blueprint(
        self,
        subject: str,
        base_concept: str,
        relation_group: str,
        related_concept: str = "",
        method_tag: str = "",
        engine_name: str = "default",
    ) -> dict[str, object] | None:
        engine_name = engine_name or "default"
        if not related_concept or not method_tag:
            blueprints = self.select_training_blueprints(subject, base_concept, relation_group, count=1, engine_name=engine_name)
            if not blueprints:
                return None
            bp = blueprints[0]
            if related_concept:
                bp["related_concept"] = related_concept
            if method_tag:
                bp["method_tag"] = method_tag
            return bp
        relation_score = 0.5
        for row in self.get_relation_rows(subject, base_concept, relation_group, engine_name=engine_name)[0]:
            if row[0] == related_concept:
                relation_score = float(row[3] or 0.5)
                break
        return {
            "subject": subject,
            "base_concept": base_concept,
            "related_concept": related_concept,
            "method_tag": method_tag,
            "relation_group": relation_group,
            "relation_score": relation_score,
            "selection_score": relation_score,
            "reason": "manual",
        }

    def select_training_blueprints(self, subject: str, base_concept: str, group: str, count: int = 2, engine_name: str = "default") -> list[dict[str, object]]:
        engine_name = engine_name or "default"
        concepts, methods = self.get_relation_rows(subject, base_concept, group, engine_name=engine_name)
        if not concepts:
            return []
        method_names = [m[0] for m in methods] or self.question_method_tags(subject)[:8] or [""]
        cur = self.conn.cursor()
        blueprints: list[dict[str, object]] = []
        for concept in concepts[: max(8, count * 4)]:
            related = concept[0]
            for method in method_names[: max(6, count * 3)]:
                usage = cur.execute(
                    """SELECT COUNT(*), COALESCE(MAX(created_at), '')
                       FROM generation_usage
                       WHERE engine_name=? AND subject=? AND base_concept=? AND related_concept=? AND method_tag=? AND relation_group=?""",
                    (engine_name, subject, base_concept, related, method, group),
                ).fetchone()
                relation_score = float(concept[3] or 0)
                method_rank = next((i + 1 for i, m in enumerate(method_names) if m == method), 99)
                penalty = float(usage[0] or 0) * 0.22 + method_rank * 0.015
                blueprints.append(
                    {
                        "subject": subject,
                        "base_concept": base_concept,
                        "related_concept": related,
                        "method_tag": method,
                        "relation_group": group,
                        "relation_score": relation_score,
                        "selection_score": relation_score - penalty,
                        "reason": concept[4] or "",
                    }
                )
        blueprints.sort(key=lambda x: float(x["selection_score"]), reverse=True)
        return blueprints[: max(1, count)]

    def source_question_for_blueprint(self, subject: str, base_concept: str, related_concept: str = "", protect_real: bool = True):
        questions = self.search_questions(subject=subject, concept=base_concept, protect_real=protect_real, limit=30)
        if not questions and related_concept:
            questions = self.search_questions(subject=subject, concept=related_concept, protect_real=protect_real, limit=30)
        if not questions:
            return None
        return self.get_question(int(questions[0][0]))

    def record_generation_usage(self, blueprint: dict[str, object], source_question_id: int | None, path: str = "", question_type: str = "", difficulty: int = 3, engine_name: str = "default") -> None:
        engine_name = engine_name or "default"
        self.conn.execute(
            """INSERT INTO generation_usage
               (engine_name, subject, base_concept, related_concept, method_tag, relation_group, question_type, difficulty, source_question_id, generated_path)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                engine_name,
                blueprint.get("subject", ""),
                blueprint.get("base_concept", ""),
                blueprint.get("related_concept", ""),
                blueprint.get("method_tag", ""),
                blueprint.get("relation_group", ""),
                question_type,
                int(difficulty or 3),
                source_question_id,
                path,
            ),
        )
        self.conn.commit()

    def insert_related_concept_after(self, subject: str, base_concept: str, new_concept: str, relation_group: str, after_concept: str, before_concept: str = "", score: float = 0.5, reason: str = "", engine_name: str = "default") -> dict[str, object]:
        engine_name = engine_name or "default"
        existing = [r[0] for r in self.get_relation_rows(subject, base_concept, relation_group, engine_name=engine_name)[0]]
        if new_concept not in self.question_concept_names(subject):
            return {"ok": False, "error": f"新考点不在当前学科题库中：{new_concept}"}
        if not existing:
            return {"ok": False, "error": "当前关系图为空，请先完整建立关系图。"}
        if after_concept and after_concept not in existing:
            return {"ok": False, "error": f"after_concept 不在当前关系图中：{after_concept}"}
        if before_concept and before_concept not in existing:
            return {"ok": False, "error": f"before_concept 不在当前关系图中：{before_concept}"}
        insert_index = len(existing)
        if after_concept:
            ai = existing.index(after_concept)
            insert_index = ai + 1
            if before_concept:
                if ai + 1 >= len(existing) or existing[ai + 1] != before_concept:
                    return {"ok": False, "error": "AI 给出的 A/B 不是相邻关系，已拒绝插入。"}
        elif before_concept:
            insert_index = existing.index(before_concept)
        reordered = [c for c in existing if c != new_concept]
        insert_index = min(insert_index, len(reordered))
        reordered.insert(insert_index, new_concept)
        cur = self.conn.cursor()
        cur.execute(
            "DELETE FROM concept_relations WHERE engine_name=? AND subject=? AND base_concept=? AND relation_group=?",
            (engine_name, subject, base_concept, relation_group),
        )
        for rank, concept in enumerate(reordered, start=1):
            cur.execute(
                """INSERT OR REPLACE INTO concept_relations
                   (engine_name, subject, base_concept, related_concept, relation_group, rank, score, reason, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)""",
                (engine_name, subject, base_concept, concept, relation_group, rank, score if concept == new_concept else 0.5, reason if concept == new_concept else ""),
            )
        self.conn.commit()
        return {"ok": True, "rank": insert_index + 1}

    def schedule_counts(self):
        return self.scheduled_counts()

    def tasks_for_date(self, next_date: str):
        rows = self.get_scheduled_plan_for_date(next_date)
        return [(f"{r[1]}（{r[14]}）", r[7], r[5], r[9], r[18]) for r in rows]

    def move_tasks_to_date(self, ids: Iterable[int], next_date: str) -> None:
        ids = list(ids)
        if not ids:
            return
        cur = self.conn.cursor()
        cur.executemany("UPDATE knowledge SET next_review_date=? WHERE id=?", [(next_date, i) for i in ids])
        self.conn.commit()

    def batch_tag(self, ids: Iterable[int], tag: str) -> None:
        cur = self.conn.cursor()
        cur.executemany("UPDATE knowledge SET tag=? WHERE id=?", [(tag, i) for i in ids])
        cur.execute("INSERT OR IGNORE INTO subject_weights (tag, weight) VALUES (?, 3)", (tag,))
        self.conn.commit()

    def get_setting(self, key: str, default: str = "") -> str:
        cur = self.conn.cursor()
        cur.execute("SELECT value FROM app_settings WHERE key=?", (key,))
        row = cur.fetchone()
        return row[0] if row else default

    def set_setting(self, key: str, value: str) -> None:
        self.conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)", (key, value))
        self.conn.commit()

    def get_review_settings(self) -> ReviewSettings:
        def as_int(key: str, default: int) -> int:
            try:
                return int(float(self.get_setting(key, str(default))))
            except ValueError:
                return default

        def as_float(key: str, default: float) -> float:
            try:
                return float(self.get_setting(key, str(default)))
            except ValueError:
                return default

        return ReviewSettings(
            exam_date=self.get_setting("exam_date", ""),
            daily_minutes=as_int("daily_minutes", 60),
            daily_max_items=as_int("daily_max_items", 25),
            preview_days=as_int("preview_days", 3),
            max_overdue_ratio=as_float("max_overdue_ratio", 0.65),
            max_tag_ratio=as_float("max_tag_ratio", 0.65),
            max_relearn_ratio=as_float("max_relearn_ratio", 0.30),
            default_importance=as_int("default_importance", 3),
            target_retrievability=as_float("target_retrievability", 0.85),
            max_backlog_ratio=as_float("max_backlog_ratio", 0.40),
        )

    def save_review_settings(self, settings: ReviewSettings) -> None:
        values = {
            "exam_date": settings.exam_date,
            "daily_minutes": str(settings.daily_minutes),
            "daily_max_items": str(settings.daily_max_items),
            "preview_days": str(settings.preview_days),
            "max_overdue_ratio": str(settings.max_overdue_ratio),
            "max_tag_ratio": str(settings.max_tag_ratio),
            "max_relearn_ratio": str(settings.max_relearn_ratio),
            "default_importance": str(settings.default_importance),
            "target_retrievability": str(settings.target_retrievability),
            "max_backlog_ratio": str(settings.max_backlog_ratio),
        }
        cur = self.conn.cursor()
        for key, value in values.items():
            cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)", (key, value))
        self.conn.commit()

    def get_subject_weights(self) -> dict[str, int]:
        cur = self.conn.cursor()
        for tag in self.get_all_tags():
            cur.execute("INSERT OR IGNORE INTO subject_weights (tag, weight) VALUES (?, 3)", (tag,))
        self.conn.commit()
        cur.execute("SELECT tag, weight FROM subject_weights ORDER BY tag")
        return {row[0]: int(row[1] or 3) for row in cur.fetchall()}

    def set_subject_weight(self, tag: str, weight: int) -> None:
        weight = max(1, min(5, int(weight)))
        self.conn.execute("INSERT OR REPLACE INTO subject_weights (tag, weight) VALUES (?, ?)", (tag, weight))
        self.conn.commit()

    def add_leave_day(self, leave_date: str, reason: str = "") -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO leave_days (leave_date, reason) VALUES (?, ?)",
            (leave_date, reason),
        )
        self.conn.commit()

    def is_leave_day(self, day: str) -> bool:
        cur = self.conn.cursor()
        cur.execute("SELECT 1 FROM leave_days WHERE leave_date=?", (day,))
        return cur.fetchone() is not None

    def get_recent_report(self, days: int = 4) -> dict[str, object]:
        today = date.today()
        start = today - timedelta(days=max(1, days) - 1)
        cur = self.conn.cursor()
        cur.execute(
            """SELECT COUNT(*), SUM(CASE WHEN status='done' THEN 1 ELSE 0 END)
               FROM review_plan WHERE scheduled_date BETWEEN ? AND ?""",
            (start.isoformat(), today.isoformat()),
        )
        planned, done = cur.fetchone()
        planned = int(planned or 0)
        done = int(done or 0)
        cur.execute(
            "SELECT COUNT(*) FROM leave_days WHERE leave_date BETWEEN ? AND ?",
            (start.isoformat(), today.isoformat()),
        )
        leave_days = int(cur.fetchone()[0] or 0)
        effective_days = max(1, days - leave_days)
        expected_scale = effective_days / max(1, days)
        adjusted_planned = max(1, round(planned * expected_scale))
        execution_score = min(100, round((done / adjusted_planned) * 100)) if planned else 100

        cur.execute(
            """SELECT AVG(score), SUM(CASE WHEN score <= 2 THEN 1 ELSE 0 END),
                      SUM(CASE WHEN score >= 4 THEN 1 ELSE 0 END), COUNT(*)
               FROM review_history WHERE review_date BETWEEN ? AND ?""",
            (start.isoformat(), today.isoformat()),
        )
        avg_score, low_count, good_count, review_count = cur.fetchone()
        avg_score = float(avg_score or 0)
        low_count = int(low_count or 0)
        good_count = int(good_count or 0)
        review_count = int(review_count or 0)

        cur.execute("SELECT half_life, last_review_date FROM knowledge")
        r_values = []
        for half_life, last_review in cur.fetchall():
            if last_review:
                try:
                    elapsed = max(0, (today - date.fromisoformat(str(last_review)[:10])).days)
                except ValueError:
                    elapsed = 0
            else:
                elapsed = 0
            r_values.append(retrievability_after(elapsed, half_life or 3.0))
        memory_health = round((sum(r_values) / len(r_values)) * 100) if r_values else 100
        if review_count:
            quality_score = round((avg_score / 6) * 100)
            memory_health = round(memory_health * 0.65 + quality_score * 0.35)

        cur.execute(
            """SELECT subject, AVG(score), COUNT(*)
               FROM review_history
               WHERE review_date BETWEEN ? AND ?
               GROUP BY subject ORDER BY AVG(score) ASC""",
            (start.isoformat(), today.isoformat()),
        )
        weak_subjects = cur.fetchall()[:3]

        settings = self.get_review_settings()
        adaptive = self.get_adaptive_context(today=today)
        remaining_days = None
        red_light = bool(adaptive.red_light)
        red_message = "\n".join(adaptive.warnings)
        if settings.exam_date:
            try:
                remaining_days = max(1, (date.fromisoformat(settings.exam_date) - today).days)
                _ = remaining_days
            except ValueError:
                pass

        recovery = "正常"
        if low_count >= 2:
            recovery = "近4天低分偏多，建议启动恢复模式：减少新学，优先复盘低分知识点。"
        elif leave_days:
            recovery = f"已记录 {leave_days} 天请假，执行力分已按有效学习日折算。"
        elif execution_score < 60:
            recovery = "建议启动恢复模式：未来3天降低新学，优先补高权重低熟练知识点。"
        elif execution_score >= 90 and memory_health >= 75:
            recovery = "状态稳定，可以保持当前节奏。"

        return {
            "start": start.isoformat(),
            "end": today.isoformat(),
            "planned": planned,
            "done": done,
            "leave_days": leave_days,
            "execution_score": execution_score,
            "memory_health": memory_health,
            "avg_score": round(avg_score, 2),
            "low_count": low_count,
            "good_count": good_count,
            "review_count": review_count,
            "weak_subjects": weak_subjects,
            "red_light": red_light,
            "red_message": red_message,
            "recovery": recovery,
            "adaptive_explanations": adaptive.explanations,
            "projected_buckets": adaptive.projected_buckets,
            "comfort_capacity": round(adaptive.comfort_capacity, 2),
            "required_capacity": round(adaptive.required_capacity, 2),
            "recommended_capacity": adaptive.recommended_capacity,
        }

    def get_friends(self):
        cur = self.conn.cursor()
        cur.execute("SELECT id, remark, ip_code FROM friends ORDER BY id DESC")
        return cur.fetchall()

    def add_friend(self, remark: str, ip_code: str) -> None:
        self.conn.execute("INSERT INTO friends (remark, ip_code) VALUES (?, ?)", (remark, ip_code))
        self.conn.commit()

    def delete_friend(self, friend_id: int) -> None:
        self.conn.execute("DELETE FROM friends WHERE id=?", (friend_id,))
        self.conn.commit()
