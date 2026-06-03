from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from math import ceil
from typing import Iterable


DEFAULT_SCHEDULE_DAYS = 10


@dataclass
class ReviewSettings:
    exam_date: str = ""
    daily_minutes: int = 60
    daily_max_items: int = 25
    preview_days: int = 3
    max_overdue_ratio: float = 0.65
    max_tag_ratio: float = 0.65
    max_relearn_ratio: float = 0.30
    default_importance: int = 3
    target_retrievability: float = 0.85
    max_backlog_ratio: float = 0.40


@dataclass
class ReviewCandidate:
    row: tuple
    score: float
    pool: str
    estimated_minutes: int
    overdue_days: int
    tag: str
    reason: str
    due_date: date | None = None
    scheduled_date: date | None = None
    deferral_risk: float = 0.0


def parse_date(value: str | None, fallback: date | None = None) -> date:
    if value:
        try:
            return date.fromisoformat(str(value)[:10])
        except ValueError:
            pass
    return fallback or date.today()


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def exam_phase(days_to_exam: int | None) -> str:
    if days_to_exam is None:
        return "normal"
    if days_to_exam <= 7:
        return "final"
    if days_to_exam <= 30:
        return "sprint"
    if days_to_exam <= 90:
        return "strengthen"
    return "normal"


def phase_weights(phase: str) -> dict[str, float]:
    if phase == "final":
        return {
            "forgetting": 12,
            "mastery": 28,
            "exam_value": 38,
            "overdue": 8,
            "wrong": 20,
            "relearn": 35,
            "exam_pressure": 18,
        }
    if phase == "sprint":
        return {
            "forgetting": 15,
            "mastery": 25,
            "exam_value": 35,
            "overdue": 10,
            "wrong": 18,
            "relearn": 32,
            "exam_pressure": 15,
        }
    if phase == "strengthen":
        return {
            "forgetting": 24,
            "mastery": 25,
            "exam_value": 28,
            "overdue": 12,
            "wrong": 15,
            "relearn": 30,
            "exam_pressure": 10,
        }
    return {
        "forgetting": 32,
        "mastery": 24,
        "exam_value": 18,
        "overdue": 16,
        "wrong": 10,
        "relearn": 28,
        "exam_pressure": 6,
    }


def estimate_minutes(mastery: int, importance: int, has_reflection: bool = False) -> int:
    if mastery <= 2:
        base = 8
    elif mastery <= 4:
        base = 5
    else:
        base = 3
    if importance >= 5:
        base += 2
    elif importance >= 4:
        base += 1
    if has_reflection:
        base += 1
    return base


def retrievability_after(days_elapsed: int | float, half_life_days: int | float | None) -> float:
    half_life = max(0.5, float(half_life_days or 3.0))
    return 2 ** (-(max(0.0, float(days_elapsed))) / half_life)


def score_to_recall(score: int) -> float:
    if score <= 2:
        return 0.15
    if score == 3:
        return 0.60
    if score == 4:
        return 0.80
    if score == 5:
        return 0.90
    return 0.97


def build_daily_plan(
    rows: Iterable[tuple],
    settings: ReviewSettings,
    subject_weights: dict[str, int],
    today: date | None = None,
) -> tuple[list[ReviewCandidate], dict[str, object]]:
    today = today or date.today()
    exam_day = parse_date(settings.exam_date, None) if settings.exam_date else None
    days_to_exam = (exam_day - today).days if exam_day else None
    phase = exam_phase(days_to_exam)
    weights = phase_weights(phase)
    preview_until = today + timedelta(days=settings.preview_days)

    candidates: list[ReviewCandidate] = []
    for row in rows:
        (
            k_id,
            content,
            reps,
            interval,
            efactor,
            mastery,
            reflection,
            tag,
            next_review_date,
            importance,
            estimated,
            wrong_count,
            low_streak,
            relearn_flag,
            *extra,
        ) = row
        half_life = float(extra[0] or 3.0) if len(extra) > 0 else 3.0
        last_review_date = extra[3] if len(extra) > 3 else None
        mastery = int(mastery or 2)
        interval = max(1, int(interval or 1))
        importance = int(importance or settings.default_importance)
        wrong_count = int(wrong_count or 0)
        low_streak = int(low_streak or 0)
        relearn_flag = int(relearn_flag or 0)
        tag = tag or "未分类"
        due_day = parse_date(next_review_date, today)
        last_day = parse_date(last_review_date, parse_date(next_review_date, today) - timedelta(days=interval))
        elapsed_days = max(0, (today - last_day).days)
        current_r = retrievability_after(elapsed_days, half_life)
        overdue_days = max(0, (today - due_day).days)
        days_until_due = (due_day - today).days

        subject_weight = int(subject_weights.get(tag, 3) or 3)
        subject_value = clamp(subject_weight / 5, 0, 1)
        item_value = clamp(importance / 5, 0, 1)
        exam_value = subject_value * 0.6 + item_value * 0.4
        forgetting = clamp((interval + overdue_days) / max(interval, 1), 0, 2) / 2
        memory_risk = 1 - current_r
        low_mastery = clamp((7 - mastery) / 6, 0, 1)
        overdue = clamp(overdue_days / max(interval, 1), 0, 2) / 2
        wrong = clamp(wrong_count / 5, 0, 1)
        exam_pressure = 0.0
        if days_to_exam is not None:
            exam_pressure = clamp((importance * subject_weight) / max(days_to_exam, 7) / 5, 0, 1)

        target_r = min(0.95, settings.target_retrievability + _item_target_boost(mastery, importance, subject_weight))
        expected_loss = exam_value * max(0.0, target_r - current_r)
        urgency = max(memory_risk, overdue)
        weakness = low_mastery * 0.55 + wrong * 0.30 + (1 if relearn_flag else 0) * 0.15
        score = (
            expected_loss * 70
            + exam_value * 24
            + urgency * 22
            + weakness * 28
            + exam_pressure * weights["exam_pressure"]
        )

        if due_day <= today:
            pool = "逾期/到期"
        elif due_day <= preview_until:
            pool = "提前减压"
            score *= 0.82
        elif days_to_exam is not None and days_to_exam <= 30 and importance >= 4 and subject_weight >= 4:
            pool = "冲刺重点"
            score *= 0.72
        else:
            continue

        if relearn_flag:
            reason = "连续低分，建议重学"
        elif overdue_days > 0:
            reason = f"逾期 {overdue_days} 天"
        elif pool == "提前减压":
            reason = f"{days_until_due} 天后到期，提前分流"
        elif pool == "冲刺重点":
            reason = "临考高权重重点"
        else:
            reason = "今日到期"

        minutes = int(estimated or 0) or estimate_minutes(mastery, importance, bool(reflection))
        candidates.append(
            ReviewCandidate(
                row=row,
                score=score,
                pool=pool,
                estimated_minutes=minutes,
                overdue_days=overdue_days,
                tag=tag,
                reason=reason,
                due_date=due_day,
                scheduled_date=today,
                deferral_risk=deferral_risk(row, subject_weights, settings, today, due_day),
            )
        )

    candidates.sort(key=lambda c: c.score, reverse=True)

    plan: list[ReviewCandidate] = []
    used_minutes = 0
    tag_counts: dict[str, int] = {}
    overdue_count = 0
    relearn_count = 0
    max_items = max(1, int(settings.daily_max_items or 25))
    max_minutes = max(5, int(settings.daily_minutes or 60))
    max_tag_count = max(1, ceil(max_items * settings.max_tag_ratio))
    max_overdue_count = max(1, ceil(max_items * settings.max_overdue_ratio))
    max_relearn_count = max(1, ceil(max_items * settings.max_relearn_ratio))

    def high_risk(c: ReviewCandidate) -> bool:
        row = c.row
        mastery = int(row[5] or 2)
        importance = int(row[9] or settings.default_importance)
        wrong_count = int(row[11] or 0)
        subject_weight = int(subject_weights.get(c.tag, 3) or 3)
        return mastery <= 2 or importance >= 5 or subject_weight >= 5 or wrong_count >= 3 or bool(row[13])

    for candidate in candidates:
        if len(plan) >= max_items:
            break
        if used_minutes + candidate.estimated_minutes > max_minutes and plan:
            continue
        tag_count = tag_counts.get(candidate.tag, 0)
        if tag_count >= max_tag_count and not high_risk(candidate):
            continue
        if candidate.overdue_days > 0 and overdue_count >= max_overdue_count and not high_risk(candidate):
            continue
        if int(candidate.row[13] or 0) and relearn_count >= max_relearn_count:
            continue
        plan.append(candidate)
        used_minutes += candidate.estimated_minutes
        tag_counts[candidate.tag] = tag_count + 1
        if candidate.overdue_days > 0:
            overdue_count += 1
        if int(candidate.row[13] or 0):
            relearn_count += 1

    # Prevent long-term starvation: if a due subject has no item in today's plan,
    # allow one very high-scoring due item to replace the lowest non-high-risk item.
    planned_tags = {c.tag for c in plan}
    due_tags = {c.tag for c in candidates if c.pool == "逾期/到期"}
    missing_due_tags = due_tags - planned_tags
    for tag in missing_due_tags:
        replacement = next((c for c in candidates if c.tag == tag and c.pool == "逾期/到期"), None)
        if not replacement or len(plan) < 2:
            continue
        lowest = min(plan, key=lambda c: c.score)
        if replacement.score > lowest.score * 0.75:
            plan.remove(lowest)
            plan.append(replacement)

    plan.sort(key=lambda c: c.score, reverse=True)
    meta = {
        "phase": phase,
        "days_to_exam": days_to_exam,
        "total_candidates": len(candidates),
        "selected": len(plan),
        "used_minutes": sum(c.estimated_minutes for c in plan),
        "max_minutes": max_minutes,
        "max_items": max_items,
        "deferred": max(0, len(candidates) - len(plan)),
    }
    return plan, meta


def deferral_risk(
    row: tuple,
    subject_weights: dict[str, int],
    settings: ReviewSettings,
    today: date,
    due_day: date,
    delay_days: int = 1,
) -> float:
    mastery = int(row[5] or 2)
    tag = row[7] or "未分类"
    interval = max(1, int(row[3] or 1))
    importance = int(row[9] or settings.default_importance)
    wrong_count = int(row[11] or 0)
    relearn_flag = int(row[13] or 0)
    half_life = float(row[14] or 3.0) if len(row) > 14 else 3.0
    last_review_date = row[17] if len(row) > 17 else None
    subject_weight = int(subject_weights.get(tag, 3) or 3)
    overdue_days = max(0, (today - due_day).days)
    last_day = parse_date(last_review_date, due_day - timedelta(days=interval))
    elapsed_on_target = max(0, (due_day + timedelta(days=delay_days) - last_day).days)
    r_on_target = retrievability_after(elapsed_on_target, half_life)
    target_r = min(0.95, settings.target_retrievability + _item_target_boost(mastery, importance, subject_weight))
    exam_value = (subject_weight / 5) * 0.6 + (importance / 5) * 0.4
    r_gap = max(0.0, target_r - r_on_target)
    risk = 0.0
    risk += r_gap * exam_value * 80
    risk += (7 - mastery) * 1.2
    risk += importance * 1.0
    risk += subject_weight * 1.0
    risk += wrong_count * 1.2
    risk += overdue_days * 1.8
    risk += (delay_days / interval) * 8
    risk += (1 - r_on_target) * 12
    if relearn_flag:
        risk += 20
    if mastery <= 2:
        risk += 8
    if importance >= 5 or subject_weight >= 5:
        risk += 5
    return risk


def _item_target_boost(mastery: int, importance: int, subject_weight: int) -> float:
    boost = 0.0
    if mastery <= 2:
        boost += 0.04
    if importance >= 5:
        boost += 0.03
    if subject_weight >= 5:
        boost += 0.03
    return boost


def minimum_safe_retrievability(mastery: int, importance: int, subject_weight: int) -> float:
    """Lowest predicted recall allowed when moving a task later.

    This is intentionally lower than target_retrievability. The target is the
    ideal review point; this safety floor is the "do not delay past here" line.
    """
    floor = 0.58
    if mastery <= 2:
        floor += 0.10
    elif mastery == 3:
        floor += 0.05
    if importance >= 5:
        floor += 0.10
    elif importance >= 4:
        floor += 0.05
    if subject_weight >= 5:
        floor += 0.08
    elif subject_weight >= 4:
        floor += 0.04
    return min(0.82, floor)


def overload_safe_retrievability(mastery: int, importance: int, subject_weight: int) -> float:
    """Emergency floor used only when a day is overloaded.

    It lets the planner trade a small memory loss for avoiding review hell,
    while still refusing moves that would make recall collapse.
    """
    floor = 0.42
    if mastery <= 2:
        floor += 0.08
    elif mastery == 3:
        floor += 0.04
    if importance >= 5:
        floor += 0.10
    elif importance >= 4:
        floor += 0.05
    if subject_weight >= 5:
        floor += 0.06
    elif subject_weight >= 4:
        floor += 0.03
    return min(0.70, floor)


def build_balanced_schedule(
    rows: Iterable[tuple],
    settings: ReviewSettings,
    subject_weights: dict[str, int],
    start: date | None = None,
    days: int = DEFAULT_SCHEDULE_DAYS,
) -> tuple[list[ReviewCandidate], dict[str, object]]:
    start = start or date.today()
    days = max(1, int(days or DEFAULT_SCHEDULE_DAYS))
    window_end = start + timedelta(days=days - 1)
    preview_end = window_end + timedelta(days=settings.preview_days)
    all_candidates, _ = build_daily_plan(rows, settings, subject_weights, today=start)

    # Add future due items in the rolling window. build_daily_plan(today=start)
    # only sees near-future candidates; this pass explicitly gives each item
    # its natural due date as the initial scheduled date.
    existing_ids = {c.row[0] for c in all_candidates}
    for row in rows:
        due_day = parse_date(row[8], start)
        if row[0] in existing_ids:
            continue
        if due_day > preview_end:
            continue
        plan_for_day, _ = build_daily_plan([row], settings, subject_weights, today=min(max(due_day, start), window_end))
        if plan_for_day:
            c = plan_for_day[0]
            c.scheduled_date = min(max(due_day, start), window_end)
            c.due_date = due_day
            c.deferral_risk = deferral_risk(row, subject_weights, settings, start, due_day)
            all_candidates.append(c)

    by_id: dict[int, ReviewCandidate] = {}
    for c in all_candidates:
        due_day = c.due_date or parse_date(c.row[8], start)
        scheduled = min(max(due_day, start), window_end)
        c.scheduled_date = scheduled
        c.due_date = due_day
        by_id[int(c.row[0])] = c
    candidates = list(by_id.values())

    hard_max_items = max(1, int(settings.daily_max_items or 25))
    hard_max_minutes = max(5, int(settings.daily_minutes or 60))

    # The user's configured daily limits are ceilings, not the desired daily
    # load. Balance against a rolling-window target so unfinished backlog does
    # not get dumped onto today just because the ceiling is high.
    balance_days = days
    total_items = max(1, len(candidates))
    total_minutes = max(5, sum(c.estimated_minutes for c in candidates))
    target_items = max(1, min(hard_max_items, ceil((total_items / balance_days) * 1.75)))
    target_minutes = max(5, min(hard_max_minutes, ceil((total_minutes / balance_days) * 2.10)))
    max_tag_count = max(1, ceil(target_items * settings.max_tag_ratio))
    initial_backlog = [c for c in candidates if c.due_date and c.due_date < start]
    recovery_mode = len(initial_backlog) > target_items * settings.max_backlog_ratio
    if recovery_mode:
        recovery_days = max(1, min(days, 10))
        max_backlog_count = max(1, ceil(len(initial_backlog) / recovery_days))
        max_backlog_minutes = max(5, ceil(sum(c.estimated_minutes for c in initial_backlog) / recovery_days))
    else:
        max_backlog_count = max(1, ceil(target_items * settings.max_backlog_ratio))
        max_backlog_minutes = max(5, ceil(target_minutes * settings.max_backlog_ratio))

    def day_load(day: date) -> tuple[int, int]:
        items = [c for c in candidates if c.scheduled_date == day]
        return len(items), sum(c.estimated_minutes for c in items)

    def day_tag_count(day: date, tag: str) -> int:
        return sum(1 for c in candidates if c.scheduled_date == day and c.tag == tag)

    def movable(c: ReviewCandidate, from_day: date, to_day: date, overload_mode: bool = False) -> bool:
        delay = (to_day - (c.due_date or from_day)).days
        extra_delay_from_today = max(0, (to_day - from_day).days)
        if delay <= 0:
            return True
        mastery = int(c.row[5] or 2)
        importance = int(c.row[9] or settings.default_importance)
        subject_weight = int(subject_weights.get(c.tag, 3) or 3)
        delay_for_hard_cap = extra_delay_from_today if c.due_date and c.due_date < from_day else delay
        risk = deferral_risk(c.row, subject_weights, settings, start, c.due_date or from_day, max(1, delay_for_hard_cap))
        half_life = float(c.row[14] or 3.0) if len(c.row) > 14 else 3.0
        interval = max(1, int(c.row[3] or 1))
        last_day = parse_date(c.row[17] if len(c.row) > 17 else None, (c.due_date or from_day) - timedelta(days=interval))
        r_now = retrievability_after(max(0, (from_day - last_day).days), half_life)
        r_on_target = retrievability_after(max(0, (to_day - last_day).days), half_life)
        normal_floor = minimum_safe_retrievability(mastery, importance, subject_weight)
        safety_floor = overload_safe_retrievability(mastery, importance, subject_weight) if overload_mode else normal_floor
        if r_on_target < safety_floor:
            if not overload_mode:
                return False
            # If an item is already below the safe line, blocking every move
            # creates review hell. In overload recovery mode, allow a short
            # deferral when the additional forgetting caused by the move is
            # small enough. This keeps the curve relevant without pretending a
            # badly overdue pile can all be rescued in one day.
            max_extra_loss = 0.10
            if mastery >= 3:
                max_extra_loss += 0.04
            if importance <= 3:
                max_extra_loss += 0.03
            if subject_weight <= 3:
                max_extra_loss += 0.02
            if c.due_date and c.due_date < from_day:
                max_extra_loss += 0.08
            if (r_now >= 0.20 and r_on_target < 0.20) or (r_now - r_on_target) > max_extra_loss:
                return False
        if int(c.row[13] or 0):
            return False
        max_delay = 2
        if overload_mode:
            max_delay = max(5, min(days - 1, 10))
        if mastery <= 2 and delay_for_hard_cap > max_delay:
            return False
        if importance >= 5 and delay_for_hard_cap > max_delay:
            return False
        if risk > (135 if overload_mode else 85):
            return False
        return True

    def is_backlog(c: ReviewCandidate, day: date) -> bool:
        return bool(c.due_date and c.due_date < day)

    def high_risk(c: ReviewCandidate) -> bool:
        mastery = int(c.row[5] or 2)
        importance = int(c.row[9] or settings.default_importance)
        subject_weight = int(subject_weights.get(c.tag, 3) or 3)
        return (
            mastery <= 2
            or importance >= 5
            or subject_weight >= 5
            or int(c.row[13] or 0)
        )

    for offset in range(days):
        day = start + timedelta(days=offset)
        while True:
            day_items_current = [c for c in candidates if c.scheduled_date == day]
            count = len(day_items_current)
            minutes = sum(c.estimated_minutes for c in day_items_current)
            backlog_items = [c for c in day_items_current if is_backlog(c, day)]
            backlog_count = len(backlog_items)
            backlog_minutes = sum(c.estimated_minutes for c in backlog_items)
            backlog_over = backlog_count > max_backlog_count or backlog_minutes > max_backlog_minutes
            if count <= target_items and minutes <= target_minutes and not backlog_over:
                break
            later_days = [start + timedelta(days=i) for i in range(offset + 1, days)]
            later_days.sort(key=lambda d: (day_load(d)[1], day_load(d)[0]))
            if not later_days:
                break
            day_items = [c for c in candidates if c.scheduled_date == day]
            if backlog_over:
                day_items.sort(key=lambda c: (0 if is_backlog(c, day) else 1, c.deferral_risk, -c.score))
            else:
                day_items.sort(key=lambda c: (c.deferral_risk, -c.score))
            moved = False
            for candidate in day_items:
                if backlog_over and not is_backlog(candidate, day):
                    continue
                for target_day in later_days:
                    target_count, target_minutes_used = day_load(target_day)
                    if target_count >= target_items or target_minutes_used + candidate.estimated_minutes > target_minutes:
                        continue
                    if day_tag_count(target_day, candidate.tag) >= max_tag_count:
                        continue
                    if not movable(candidate, day, target_day, overload_mode=True):
                        continue
                    candidate.scheduled_date = target_day
                    delay = (target_day - (candidate.due_date or day)).days
                    base_reason = candidate.reason.split("；平衡排班顺延")[0]
                    candidate.reason = f"{base_reason}；平衡排班顺延{max(0, delay)}天"
                    risk_delay = max(1, (target_day - day).days if candidate.due_date and candidate.due_date < day else delay)
                    candidate.deferral_risk = deferral_risk(candidate.row, subject_weights, settings, start, candidate.due_date or day, risk_delay)
                    moved = True
                    break
                if moved:
                    break
            if not moved:
                break

    # Seed the rolling window so the user always sees a forward plan instead
    # of a few overloaded days followed by nothing. This still goes through
    # movable(), so memory safety floors and high-risk caps remain in force.
    if len(candidates) >= days:
        min_seed_items = 1
        for offset in range(days):
            target_day = start + timedelta(days=offset)
            if day_load(target_day)[0] >= min_seed_items:
                continue
            donor_days = [start + timedelta(days=i) for i in range(offset)]
            donor_days.sort(key=lambda d: day_load(d)[0], reverse=True)
            seeded = False
            for donor_day in donor_days:
                donor_count, _donor_minutes = day_load(donor_day)
                if donor_count <= min_seed_items:
                    continue
                donor_items = [c for c in candidates if c.scheduled_date == donor_day]
                donor_items.sort(
                    key=lambda c: (
                        c.deferral_risk,
                        -int(c.row[5] or 2),
                        int(c.row[9] or settings.default_importance),
                    )
                )
                for candidate in donor_items:
                    if not movable(candidate, donor_day, target_day, overload_mode=True):
                        continue
                    candidate.scheduled_date = target_day
                    delay = (target_day - (candidate.due_date or donor_day)).days
                    base_reason = candidate.reason.split("；滚动10天防饥饿顺延")[0].split("；平衡排班顺延")[0]
                    candidate.reason = f"{base_reason}；滚动10天防饥饿顺延{max(0, delay)}天"
                    risk_delay = max(1, (target_day - donor_day).days if candidate.due_date and candidate.due_date < donor_day else delay)
                    candidate.deferral_risk = deferral_risk(
                        candidate.row,
                        subject_weights,
                        settings,
                        start,
                        candidate.due_date or donor_day,
                        risk_delay,
                    )
                    seeded = True
                    break
                if seeded:
                    break

    # Balance daily composition: avoid all-hard days by sorting within each day
    # using score while preserving the selected day.
    candidates.sort(key=lambda c: (c.scheduled_date or start, -c.score))
    meta = {
        "start": start.isoformat(),
        "days": days,
        "items": len(candidates),
        "target_items": target_items,
        "target_minutes": target_minutes,
        "hard_max_items": hard_max_items,
        "hard_max_minutes": hard_max_minutes,
        "balance_days": balance_days,
    }
    return candidates, meta
