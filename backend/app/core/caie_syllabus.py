"""Canonical CAIE O-Level syllabus registry and scope-validation helpers."""

from dataclasses import dataclass
import re
from typing import Optional, Tuple


class OutOfSyllabusError(ValueError):
    """Raised when a quiz request or generated question falls outside CAIE O-Level scope."""


@dataclass(frozen=True)
class SyllabusSpec:
    key: str
    code: str
    title: str
    aliases: Tuple[str, ...]
    topics: Tuple[str, ...]
    scope_notes: str
    exclusions: Tuple[str, ...]
    out_of_syllabus_patterns: Tuple[str, ...] = ()
    in_scope_anchors: Tuple[str, ...] = ()


CAIE_SYLLABI: dict[str, SyllabusSpec] = {
    "history": SyllabusSpec(
        key="history",
        code="2059/01",
        title="CAIE O-Level Pakistan Studies Paper 1 — The History and Culture of Pakistan",
        aliases=(
            "history",
            "pak studies",
            "pak_studies",
            "pakistan studies",
            "pakistan_studies",
            "pakistan studies paper 1",
            "pakistan studies history",
            "pak studies history",
            "2059/01",
            "2059/1",
            "2059",
        ),
        topics=(
            "Cultural and political background to the Pakistan Movement (c.1700–1857)",
            "The emergence of Pakistan (1858–1947)",
            "Nationhood (1947–1999)",
        ),
        scope_notes=(
            "Cover ONLY the history and culture of the Indian Subcontinent and Pakistan from c.1700 to 1999 "
            "(e.g., Mughal decline, religious reformers, East India Company, War of Independence 1857, Sir Syed Ahmed Khan, "
            "languages, Partition of Bengal, Simla Deputation, Muslim League, Morley-Minto & Montagu-Chelmsford reforms, "
            "Lucknow Pact, Khilafat Movement, Simon Commission, Nehru Report, Jinnah's 14 Points, Allama Iqbal & Chaudhry Rehmat Ali, "
            "Round Table Conferences, Government of India Act 1935, 1937 elections & Congress Rule, Lahore/Pakistan Resolution 1940, "
            "Cripps/Cabinet Mission, Quit India, Gandhi-Jinnah talks, 1945–46 elections, Partition 1947, early problems 1947–48, "
            "early ministries, Ayub Khan, separation of East Pakistan 1971, Zulfikar Ali Bhutto, Zia-ul-Haq, Benazir Bhutto, Nawaz Sharif, "
            "and Pakistan's foreign relations up to 1999). "
            "If World War I or World War II is referenced, focus STRICTLY on its impact on British India and the Pakistan Movement — "
            "never on European, Pacific, or global battles/politics."
        ),
        exclusions=(
            "General World History, European History, American History, or Ancient/Medieval non-Subcontinent history",
            "Ancient Rome, Ancient Greece, Egypt, Renaissance, French Revolution, Russian Revolution, Industrial Revolution",
            "US Civil War, Napoleon, Holocaust, Pearl Harbor, D-Day, Battle of Stalingrad, European Cold War alliances",
            "Post-1999 current affairs outside the 2059/01 syllabus boundary",
        ),
        out_of_syllabus_patterns=(
            r"\bworld history\b",
            r"\beuropean history\b",
            r"\bamerican history\b",
            r"\bfrench revolution\b",
            r"\brussian revolution\b",
            r"\bbolshevik\b",
            r"\bamerican civil war\b",
            r"\bamerican revolution\b",
            r"\broman empire\b",
            r"\bancient (?:rome|greece|egypt|china|mesopotamia)\b",
            r"\brenaissance\b",
            r"\bnapoleon\b",
            r"\bindustrial revolution\b",
            r"\bholocaust\b",
            r"\badolf hitler\b",
            r"\bnazi germany\b",
            r"\bpearl harbor\b",
            r"\bd-?day\b",
            r"\bstalingrad\b",
            r"\bming dynasty\b",
            r"\baztec\b",
            r"\binca\b",
            r"\bvikings?\b",
            r"\bmagna carta\b",
            r"\bcrusades?\b",
            r"\bprotestant reformation\b",
            r"\bcivil war in (?:england|spain|america)\b",
            r"\bworld war\s*(?:i|ii|1|2)\b",
        ),
        in_scope_anchors=(
            "pakistan", "india", "subcontinent", "bengal", "muslim league", "congress",
            "jinnah", "gandhi", "iqbal", "khilafat", "cripps", "quit india", "simla",
            "lucknow", "lahore", "cabinet mission", "rowlatt", "montagu", "chelmsford",
            "british india", "2059", "mughal", "1947", "1857", "sir syed", "partition",
            "pakistan movement", "defence of india",
        ),
    ),
    "geography": SyllabusSpec(
        key="geography",
        code="2059/02",
        title="CAIE O-Level Pakistan Studies Paper 2 — The Environment of Pakistan",
        aliases=(
            "geography",
            "environment of pakistan",
            "pakistan studies geography",
            "pak studies geography",
            "pakistan studies paper 2",
            "2059/02",
            "2059/2",
        ),
        topics=(
            "The land of Pakistan (location, topography, climate)",
            "Natural resources – an issue of sustainability (water, forests, minerals, fishing)",
            "Power resources",
            "Agricultural development",
            "Industrial development",
            "Trade",
            "Transport and telecommunications",
            "Population and employment",
        ),
        scope_notes=(
            "Cover ONLY the geography, environment, resources, agriculture, industry, trade, transport, "
            "and population of Pakistan per CAIE 2059/02."
        ),
        exclusions=(
            "Unrelated regional/world geography with no direct connection to Pakistan",
            "Non-CAIE geology, astrophysics, or unrelated political history",
        ),
        out_of_syllabus_patterns=(
            r"\bworld history\b",
            r"\broman empire\b",
            r"\bfrench revolution\b",
        ),
    ),
    "islamiat": SyllabusSpec(
        key="islamiat",
        code="2058",
        title="CAIE O-Level Islamiyat (2058)",
        aliases=("islamiat", "islamiyat", "2058", "2058/01", "2058/02"),
        topics=(
            "Major themes of the Qur'an",
            "The history and importance of the Qur'an",
            "The life and importance of the Prophet Muhammad (pbuh)",
            "The first Islamic community",
            "Major teachings in the Hadiths of the Prophet",
            "The history and importance of the Hadiths",
            "The period of rule of the Rightly Guided Caliphs and their importance as leaders",
            "The Articles of Faith and the Pillars of Islam",
        ),
        scope_notes=(
            "Cover ONLY the CAIE O-Level Islamiyat (2058) Paper 1 and Paper 2 syllabus listed above. "
            "Keep questions respectful, accurate, and aligned strictly to CAIE 2058."
        ),
        exclusions=(
            "Modern geopolitical conflicts or sectarian polemics outside CAIE 2058",
            "World History unrelated to the Qur'an, Hadith, Seerah, First Community, or Rightly Guided Caliphs",
        ),
        out_of_syllabus_patterns=(
            r"\bworld history\b",
            r"\bfrench revolution\b",
            r"\broman empire\b",
            r"\bworld war\s*(?:i|ii|1|2)\b",
        ),
    ),
    "physics": SyllabusSpec(
        key="physics",
        code="5054",
        title="CAIE O-Level Physics (5054)",
        aliases=("physics", "5054", "5054/01", "5054/02"),
        topics=(
            "Motion, forces and energy",
            "Thermal physics",
            "Waves",
            "Electricity and magnetism",
            "Nuclear physics",
            "Space physics",
        ),
        scope_notes=(
            "Cover ONLY concepts, formulas, units, and applications in the CAIE O-Level Physics (5054) syllabus. "
            "Keep mathematics at O-Level standard (no calculus)."
        ),
        exclusions=(
            "A-Level or university physics (e.g., calculus derivations, quantum field theory, special/general relativity, Maxwell's equations)",
            "History, geography, or non-physics topics",
        ),
        out_of_syllabus_patterns=(
            r"\bworld history\b",
            r"\bquantum field theory\b",
            r"\bgeneral relativity\b",
            r"\bschrodinger equation\b",
            r"\blagrangian mechanics\b",
        ),
    ),
    "economics": SyllabusSpec(
        key="economics",
        code="2281",
        title="CAIE O-Level Economics (2281)",
        aliases=("economics", "econ", "2281", "2281/01", "2281/02"),
        topics=(
            "The basic economic problem",
            "The allocation of resources",
            "Microeconomic decision makers",
            "Government and the macroeconomy",
            "Economic development",
            "International trade and globalisation",
        ),
        scope_notes=(
            "Cover ONLY the CAIE O-Level Economics (2281) syllabus listed above. "
            "Use O-Level terminology and avoid A-Level/university econometrics or calculus."
        ),
        exclusions=(
            "A-Level/university economics (e.g., indifference curves, IS-LM, game theory, econometrics)",
            "World History unrelated to basic economic concepts in 2281",
        ),
        out_of_syllabus_patterns=(
            r"\bworld history\b",
            r"\bfrench revolution\b",
            r"\bis-?lm\b",
            r"\beconometrics\b",
            r"\bindifference curves?\b",
        ),
    ),
    "math": SyllabusSpec(
        key="math",
        code="4024",
        title="CAIE O-Level Mathematics D (4024)",
        aliases=("math", "maths", "mathematics", "mathematics d", "4024", "4024/01", "4024/02"),
        topics=(
            "Number",
            "Algebra and graphs",
            "Coordinate geometry",
            "Geometry",
            "Mensuration",
            "Trigonometry",
            "Transformations and vectors",
            "Probability",
            "Statistics",
        ),
        scope_notes=(
            "Cover ONLY the CAIE O-Level Mathematics D (4024) syllabus. "
            "Do NOT include Additional Mathematics (4037) or A-Level topics such as calculus/integration, "
            "complex numbers, logarithms, or binomial expansion."
        ),
        exclusions=(
            "Calculus (differentiation/integration), complex numbers, differential equations, advanced matrices beyond 4024",
            "World History or non-mathematics topics",
        ),
        out_of_syllabus_patterns=(
            r"\bworld history\b",
            r"\bcomplex numbers?\b",
            r"\blaplace transform\b",
            r"\bfourier\b",
        ),
    ),
}

_ALIAS_TO_KEY: dict[str, str] = {}
for _key, _spec in CAIE_SYLLABI.items():
    _ALIAS_TO_KEY[_key.casefold()] = _key
    for _alias in _spec.aliases:
        _ALIAS_TO_KEY[_alias.casefold()] = _key


def supported_subject_keys() -> Tuple[str, ...]:
    return tuple(CAIE_SYLLABI.keys())


def resolve_syllabus(raw_subject: str) -> SyllabusSpec:
    """Normalize a subject name/alias/code to its canonical CAIE SyllabusSpec."""
    normalized = re.sub(r"\s+", " ", (raw_subject or "").strip()).casefold()
    canonical = _ALIAS_TO_KEY.get(normalized)
    if canonical is None:
        allowed = ", ".join(f"{s.key} ({s.code})" for s in CAIE_SYLLABI.values())
        raise OutOfSyllabusError(
            f"Unsupported subject '{raw_subject}'. Quizzes are strictly restricted to CAIE O-Level subjects: {allowed}."
        )
    return CAIE_SYLLABI[canonical]


def _matches_out_of_syllabus(text: str, spec: SyllabusSpec) -> Optional[str]:
    lowered = (text or "").casefold()
    if not lowered:
        return None
    has_anchor = any(anchor in lowered for anchor in spec.in_scope_anchors) if spec.in_scope_anchors else False
    for pattern in spec.out_of_syllabus_patterns:
        match = re.search(pattern, lowered, flags=re.IGNORECASE)
        if not match:
            continue
        # For 2059/01, allow WWI/WWII references when explicitly tied to Subcontinent/Pakistan Movement
        if spec.key == "history" and "world war" in match.group(0).casefold() and has_anchor:
            continue
        return match.group(0)
    return None


def validate_topic_in_syllabus(topic: Optional[str], spec: SyllabusSpec) -> None:
    """Raise OutOfSyllabusError if the requested topic is clearly outside the CAIE syllabus."""
    if not topic:
        return
    flagged = _matches_out_of_syllabus(topic, spec)
    if flagged:
        topics_preview = "; ".join(spec.topics)
        raise OutOfSyllabusError(
            f"Topic '{topic}' is outside {spec.title} (matched out-of-syllabus term: '{flagged}'). "
            f"Choose a topic from: {topics_preview}."
        )


def validate_question_in_syllabus(prompt: str, options_text: str, spec: SyllabusSpec) -> None:
    """Post-generation safeguard rejecting clearly off-syllabus questions."""
    combined = f"{prompt} {options_text}"
    flagged = _matches_out_of_syllabus(combined, spec)
    if flagged:
        raise OutOfSyllabusError(
            f"Generated question referenced out-of-syllabus content ('{flagged}') for {spec.title}."
        )


def match_approved_topic(raw_topic: Optional[str], spec: SyllabusSpec) -> Optional[str]:
    """Match an LLM-returned syllabusTopic to a canonical approved topic for `spec`."""
    if not raw_topic or not str(raw_topic).strip():
        return None
    candidate = re.sub(r"\s+", " ", str(raw_topic).strip()).casefold()
    for approved in spec.topics:
        approved_cf = approved.casefold()
        if candidate == approved_cf or candidate in approved_cf or approved_cf in candidate:
            return approved
    # Token-overlap fallback (must share at least 2 meaningful words)
    stop = {"the", "and", "for", "with", "from", "its", "their", "into", "of", "to", "in", "on"}
    cand_tokens = {t for t in re.findall(r"[a-z]{3,}", candidate) if t not in stop}
    if not cand_tokens:
        return None
    best_topic = None
    best_overlap = 0
    for approved in spec.topics:
        app_tokens = {t for t in re.findall(r"[a-z]{3,}", approved.casefold()) if t not in stop}
        overlap = len(cand_tokens & app_tokens)
        if overlap > best_overlap:
            best_overlap = overlap
            best_topic = approved
    return best_topic if best_overlap >= 2 else None
