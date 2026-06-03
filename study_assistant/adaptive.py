from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from math import ceil, log2
from typing import Iterable

from .scheduler import ReviewSettings, exam_phase, parse_date


@dataclass
class AdaptiveContext:
    settings: ReviewSettings
    subject_weights: dict[str, float]
    projected_buckets: dict[str, int]
    comfort_capacity: float
    required_capacity: float
    recommended_capacity: int
    red_light: bool
    warnings: list[str] = field(default_factory=list)
    explanations: list[str] = field(default_factory=list)


class AdaptiveEngine:
    def __init__(
        self,
        base_settings: ReviewSettings,
        base_subject_weights: dict[str, int],
        rows: Iterable[tuple],
        daily_history: Iterable[tuple] = (),
        subject_history: Iterable[tuple] = (),
        today: date | None = None,
    ):
        self.base_settings = base_settings
        self.base_subject_weights = dict(base_subject_weights)
        self.rows = list(rows)
        self.daily_history = list(daily_history)
        self.subject_history = list(subject_history)
        self.today = today or date.today()

    def build_context(self) -> AdaptiveContext:
        dynamic = ReviewSettings(**self.base_settings.__dict__)
        days_to_exam = self._days_to_exam()
        phase = exam_phase(days_to_exam)
        dynamic.target_retrievability = self._phase_target_r(phase)

        projected_buckets = self._project_buckets(dynamic)
        required_capacity = self._required_capacity(projected_buckets)
        comfort_capacity = self._comfort_capacity()
        recommended = max(1, ceil(max(comfort_capacity, required_capacity)))
        user_cap = max(1, int(self.base_settings.daily_max_items or 25))
        soft_cap = max(user_cap, ceil(user_cap * 1.3))
        red_light = required_capacity > soft_cap
        dynamic.daily_max_items = min(max(recommended, user_cap), soft_cap)

        subject_weights, subject_explanations = self._effective_subject_weights()

        warnings: list[str] = []
        explanations: list[str] = []
        explanations.append(f"舒适水位：最近7天约 {comfort_capacity:.1f} 条/天")
        explanations.append(f"半衰期投影：未来10天最低需求约 {required_capacity:.1f} 条/天")
        explanations.append(f"推荐今日容量：{dynamic.daily_max_items} 条")
        explanations.append(f"目标提取率R：{dynamic.target_retrievability:.2f}")
        explanations.extend(subject_explanations)
        if red_light:
            warnings.append(
                f"红灯：未来10天投影需求 {required_capacity:.1f} 条/天，超过当前上限 {user_cap} 条/天。"
            )
        elif required_capacity > comfort_capacity + 2:
            warnings.append(
                f"黄灯：未来10天需求高于近期舒适水位约 {required_capacity - comfort_capacity:.1f} 条/天。"
            )

        return AdaptiveContext(
            settings=dynamic,
            subject_weights=subject_weights,
            projected_buckets=projected_buckets,
            comfort_capacity=comfort_capacity,
            required_capacity=required_capacity,
            recommended_capacity=dynamic.daily_max_items,
            red_light=red_light,
            warnings=warnings,
            explanations=explanations,
        )

    def _days_to_exam(self) -> int | None:
        if not self.base_settings.exam_date:
            return None
        try:
            return (date.fromisoformat(self.base_settings.exam_date) - self.today).days
        except ValueError:
            return None

    def _phase_target_r(self, phase: str) -> float:
        if phase == "final":
            return 0.93
        if phase == "sprint":
            return 0.90
        if phase == "strengthen":
            return 0.85
        return 0.80

    def _interval_from_half_life(self, half_life: float, target_r: float) -> int:
        target_r = min(0.97, max(0.50, target_r))
        interval = -max(0.5, half_life) * log2(target_r)
        return max(1, ceil(interval))

    def _project_buckets(self, settings: ReviewSettings, horizon_days: int = 10) -> dict[str, int]:
        buckets = {
            (self.today + timedelta(days=i)).isoformat(): 0
            for i in range(horizon_days)
        }
        if settings.exam_date:
            exam_day = parse_date(settings.exam_date, self.today + timedelta(days=180))
        else:
            exam_day = self.today + timedelta(days=180)
        horizon_end = min(exam_day, self.today + timedelta(days=horizon_days - 1))

        for row in self.rows:
            half_life = float(row[14] or 3.0) if len(row) > 14 else 3.0
            interval = max(1, int(row[3] or 1))
            last_review = row[17] if len(row) > 17 else None
            if last_review:
                cursor = parse_date(last_review, self.today)
            else:
                cursor = parse_date(row[8], self.today) - timedelta(days=interval)
            projected_h = max(0.5, half_life)
            safety_boost = self._item_target_boost(row)

            while cursor < horizon_end:
                target_r = min(0.95, settings.target_retrievability + safety_boost)
                interval_days = self._interval_from_half_life(projected_h, target_r)
                cursor = cursor + timedelta(days=interval_days)
                if cursor < self.today:
                    cursor = self.today
                if cursor > horizon_end:
                    break
                buckets[cursor.isoformat()] = buckets.get(cursor.isoformat(), 0) + 1
                projected_h = min(180.0, projected_h * self._growth_factor(row))
                cursor = cursor + timedelta(days=1)
        return buckets

    def _item_target_boost(self, row: tuple) -> float:
        mastery = int(row[5] or 2)
        importance = int(row[9] or self.base_settings.default_importance)
        tag = row[7] or "未分类"
        subject_weight = int(self.base_subject_weights.get(tag, 3) or 3)
        boost = 0.0
        if mastery <= 2:
            boost += 0.04
        if importance >= 5:
            boost += 0.03
        if subject_weight >= 5:
            boost += 0.03
        return boost

    def _growth_factor(self, row: tuple) -> float:
        mastery = int(row[5] or 2)
        if mastery >= 5:
            return 1.8
        if mastery == 4:
            return 1.45
        if mastery == 3:
            return 1.15
        return 0.95

    def _required_capacity(self, buckets: dict[str, int]) -> float:
        if not buckets:
            return 0.0
        loads = list(buckets.values())
        avg = sum(loads) / len(loads)
        peak = max(loads)
        return max(avg, peak * 0.65)

    def _comfort_capacity(self) -> float:
        if not self.daily_history:
            return float(self.base_settings.daily_max_items or 25)
        by_day: dict[str, int] = {}
        for review_date, count in self.daily_history:
            by_day[str(review_date)] = int(count or 0)
        last_7 = [
            (self.today - timedelta(days=i)).isoformat()
            for i in range(7)
        ]
        values = [by_day.get(day, 0) for day in last_7]
        nonzero = [v for v in values if v > 0]
        if not nonzero:
            return float(max(1, self.base_settings.daily_max_items * 0.7))
        return (sum(nonzero) / len(nonzero)) * 1.15

    def _effective_subject_weights(self) -> tuple[dict[str, float], list[str]]:
        weights = {k: float(v) for k, v in self.base_subject_weights.items()}
        explanations: list[str] = []
        subject_scores: dict[str, list[int]] = {}
        for _day, subject, avg_score, count in self.subject_history:
            if subject is None:
                continue
            subject_scores.setdefault(str(subject), []).append(float(avg_score or 0))
        for subject, scores in subject_scores.items():
            if not scores:
                continue
            avg = sum(scores) / len(scores)
            if avg and avg < 3.2:
                old = weights.get(subject, 3.0)
                weights[subject] = min(7.0, old + 1.0)
                explanations.append(f"{subject} 近况偏弱，临时权重 {old:.1f} -> {weights[subject]:.1f}")
            elif avg >= 5.0:
                old = weights.get(subject, 3.0)
                weights[subject] = max(1.0, old - 0.3)
        return weights, explanations
