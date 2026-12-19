"""Conservative progress summaries from explicit student assessments only."""

from collections import defaultdict
from datetime import datetime
import re


MIN_ATTEMPTS_FOR_PRIORITY = 3
PRIORITY_THRESHOLD = 0.60
DEVELOPING_THRESHOLD = 0.75
EXISTING_SUBJECTS = ("history", "geography", "economics", "islamiat", "physics", "math")


def _normalize_label(value: str | None) -> str:
    return re.sub(r"\s+", " ", (value or "").strip()).casefold()


def _parse_timestamp(value: str | None) -> datetime:
    try:
        return datetime.fromisoformat(value or "")
    except (TypeError, ValueError):
        return datetime.min


def build_assessment_progress(assessments: list[dict], subject: str | None = None) -> dict:
    """Aggregate only supplied-rubric assessments; leave unsupported data unclassified."""
    selected = [
        item for item in assessments
        if subject is None or item.get("subject") == subject
    ]
    criteria_based = [
        item for item in selected
        if item.get("marking_basis") == "provided_criteria"
    ]
    diagnostic_records = [
        item for item in criteria_based
        if item.get("rubric_id") and item.get("confidence") in {"medium", "high"}
    ]
    low_confidence_count = sum(item.get("confidence") == "low" for item in selected)
    indicative_count = sum(
        item.get("marking_basis") != "provided_criteria" for item in selected
    )

    groups: dict[tuple, dict] = defaultdict(lambda: {"attempts": []})
    for assessment in diagnostic_records:
        topic = assessment.get("topic_tag")
        topic_key = _normalize_label(topic)
        rubric_id = assessment.get("rubric_id")
        for criterion in assessment.get("criteria", []):
            criterion_name = str(criterion.get("criterion", "")).strip()
            criterion_key = _normalize_label(criterion_name)
            if not criterion_key:
                continue
            key = (
                assessment.get("subject", "unknown"),
                topic_key,
                rubric_id,
                criterion_key,
            )
            group = groups[key]
            group.setdefault("subject", assessment.get("subject", "unknown"))
            group.setdefault("topic_tag", topic.strip() if isinstance(topic, str) and topic.strip() else None)
            group.setdefault("criterion", criterion_name)
            group["attempts"].append({
                "marks_awarded": int(criterion.get("marks_awarded", 0)),
                "marks_available": int(criterion.get("marks_available", 0)),
                "timestamp": assessment.get("created_at"),
                "evidence": criterion.get("evidence"),
                "feedback": criterion.get("feedback"),
            })

    skill_progress = []
    for group in groups.values():
        attempts = sorted(group["attempts"], key=lambda item: _parse_timestamp(item["timestamp"]))
        marks_awarded = sum(item["marks_awarded"] for item in attempts)
        marks_available = sum(item["marks_available"] for item in attempts)
        if marks_available <= 0:
            continue
        attainment = marks_awarded / marks_available
        count = len(attempts)

        if count < MIN_ATTEMPTS_FOR_PRIORITY:
            status = "insufficient_evidence"
        elif attainment < PRIORITY_THRESHOLD:
            status = "practice_priority"
        elif attainment < DEVELOPING_THRESHOLD:
            status = "developing"
        else:
            status = "on_track"

        trend_change = None
        if count >= MIN_ATTEMPTS_FOR_PRIORITY + 1:
            midpoint = count // 2
            earlier = attempts[:midpoint]
            recent = attempts[midpoint:]
            earlier_possible = sum(item["marks_available"] for item in earlier)
            recent_possible = sum(item["marks_available"] for item in recent)
            if earlier_possible and recent_possible:
                earlier_score = sum(item["marks_awarded"] for item in earlier) / earlier_possible
                recent_score = sum(item["marks_awarded"] for item in recent) / recent_possible
                trend_change = round((recent_score - earlier_score) * 100, 1)

        group_result = {
            "subject": group["subject"],
            "topic_tag": group["topic_tag"],
            "criterion": group["criterion"],
            "attempts": count,
            "marks_awarded": marks_awarded,
            "marks_available": marks_available,
            "attainment_percent": round(attainment * 100, 1),
            "status": status,
            "trend_change_percentage_points": trend_change,
            "last_attempted": max(
                (item["timestamp"] for item in attempts if item["timestamp"]),
                key=_parse_timestamp,
                default=None,
            ),
            "latest_evidence": attempts[-1].get("evidence"),
            "latest_feedback": attempts[-1].get("feedback"),
        }
        skill_progress.append(group_result)

    skill_progress.sort(
        key=lambda item: (
            item["status"] != "practice_priority",
            item["attainment_percent"],
            -item["attempts"],
        )
    )
    subject_summaries = []
    subjects = (subject,) if subject else EXISTING_SUBJECTS
    for subject_name in subjects:
        subject_records = [item for item in selected if item.get("subject") == subject_name]
        subject_criteria = [
            item for item in subject_records
            if item.get("marking_basis") == "provided_criteria"
        ]
        subject_diagnostic = [
            item for item in subject_criteria
            if item.get("rubric_id") and item.get("confidence") in {"medium", "high"}
        ]
        subject_low_confidence = sum(item.get("confidence") == "low" for item in subject_records)
        awarded = sum(int(item.get("marks_awarded", 0)) for item in subject_diagnostic)
        available = sum(int(item.get("marks_available", 0)) for item in subject_diagnostic)
        subject_skills = [item for item in skill_progress if item["subject"] == subject_name]
        subject_summaries.append({
            "subject": subject_name,
            "total_assessments": len(subject_records),
            "criteria_based_assessments": len(subject_criteria),
            "diagnostic_assessments": len(subject_diagnostic),
            "low_confidence_assessments": subject_low_confidence,
            "indicative_assessments": len(subject_records) - len(subject_criteria),
            "criteria_marks_awarded": awarded,
            "criteria_marks_available": available,
            "criteria_score_percent": round(awarded / available * 100, 1) if available else None,
            "practice_priority_count": sum(item["status"] == "practice_priority" for item in subject_skills),
        })

    return {
        "subject": subject,
        "total_assessments": len(selected),
        "criteria_based_assessments": len(criteria_based),
        "diagnostic_assessments": len(diagnostic_records),
        "low_confidence_assessments": low_confidence_count,
        "indicative_assessments": indicative_count,
        "subject_summaries": subject_summaries,
        "practice_priorities": [
            item for item in skill_progress if item["status"] == "practice_priority"
        ],
        "skill_progress": skill_progress,
    }