"""Deterministic, explainable resume-to-job-description match analyzer."""

from __future__ import annotations

import math
import re
from collections import Counter
from datetime import datetime, timezone

from .skills import extract_skills

STOPWORDS = frozenset(
    {
        "a", "about", "above", "across", "after", "again", "against", "all", "also", "am",
        "an", "and", "any", "are", "aren", "as", "at", "be", "because", "been", "before",
        "being", "below", "between", "both", "but", "by", "can", "could", "did", "do",
        "does", "doing", "down", "during", "each", "either", "etc", "even", "ever", "every",
        "few", "for", "from", "further", "get", "getting", "got", "great", "had", "has",
        "have", "having", "he", "her", "here", "hers", "him", "his", "how", "however", "i",
        "if", "in", "include", "including", "into", "is", "it", "its", "just", "keep",
        "know", "like", "looking", "make", "many", "may", "me", "might", "more", "most",
        "must", "my", "need", "new", "no", "nor", "not", "now", "of", "off", "on", "once",
        "one", "only", "or", "other", "our", "ours", "out", "over", "own", "part", "per",
        "plus", "role", "same", "see", "she", "should", "since", "so", "some", "strong",
        "such", "team", "than", "that", "the", "their", "them", "then", "there", "these",
        "they", "this", "those", "through", "to", "too", "under", "until", "up", "upon",
        "us", "use", "used", "using", "very", "want", "was", "we", "well", "were", "what",
        "when", "where", "which", "while", "who", "will", "with", "within", "without",
        "work", "working", "would", "year", "years", "you", "your", "yours",
        # Common JD filler words
        "ability", "applicant", "applicants", "apply", "benefits", "candidate", "candidates",
        "company", "competitive", "culture", "day", "days", "degree", "description", "driven",
        "employment", "equal", "experience", "experienced", "fast", "full", "ideal", "impact",
        "join", "job", "minimum", "opportunity", "paced", "passion", "passionate", "position",
        "preferred", "qualifications", "required", "requirements", "responsibilities", "salary",
        "skills", "status", "summary", "things", "time", "title", "type", "understanding",
        "world", "build", "building", "help", "helping", "ensure", "ensuring", "able",
        "good", "best", "high", "level", "large", "small", "multiple", "various", "related",
        "relevant", "equivalent", "proven", "solid", "deep", "hands", "excellent", "familiar",
        "familiarity", "proficiency", "proficient", "knowledge", "bonus", "nice", "range",
        "hybrid", "remote", "onsite", "location", "benefits", "health", "insurance", "equity",
        "vacation", "pto", "dental", "vision", "401k", "gender", "race", "religion",
        "disability", "veteran", "protected", "affirmative", "action", "diverse", "diversity",
        "inclusion", "inclusive", "employer", "environment", "collaborate", "collaborating",
        "deliver", "delivering", "develop", "developing", "design", "designing", "maintain",
        "maintaining", "support", "supporting", "create", "creating", "write", "writing",
        "manage", "managing", "lead", "leading", "own", "owning", "grow", "growing",
        "environment", "successfully", "effectively", "closely", "actively", "highly",
        "self", "starter", "motivated", "detail", "oriented", "player", "bonus",
    }
)

ACTION_VERBS = frozenset(
    {
        "achieved", "accelerated", "architected", "automated", "built", "championed",
        "collaborated", "consolidated", "coordinated", "created", "cut", "decreased",
        "delivered", "deployed", "designed", "developed", "drove", "eliminated", "enabled",
        "engineered", "enhanced", "established", "executed", "expanded", "founded",
        "generated", "grew", "implemented", "improved", "increased", "initiated", "integrated",
        "introduced", "launched", "led", "mentored", "migrated", "modernized", "optimized",
        "orchestrated", "overhauled", "owned", "partnered", "pioneered", "planned", "produced",
        "reduced", "refactored", "redesigned", "reengineered", "resolved", "scaled", "shipped",
        "simplified", "spearheaded", "standardized", "streamlined", "strengthened", "transformed",
        "upgraded", "validated",
    }
)

SECTION_PATTERNS: dict[str, str] = {
    "summary": r"\b(summary|objective|profile|about me|professional summary)\b",
    "experience": r"\b(experience|work history|employment|career history|professional experience)\b",
    "skills": r"\b(skills|technical skills|core competencies|technologies|tech stack)\b",
    "education": r"\b(education|academic|qualifications|university|degree)\b",
    "projects": r"\b(projects|selected projects|key projects|open source|portfolio)\b",
    "certifications": r"\b(certifications?|licenses?|credentials?)\b",
}

DEGREE_PATTERNS: list[tuple[str, str, int]] = [
    (r"\b(ph\.?\s*d\.?|doctorate|doctoral)\b", "PhD / Doctorate", 4),
    (r"\b(m\.?\s*s\.?|m\.?\s*sc\.?|m\.?\s*tech|m\.?\s*eng|mba|master(?:'s|s)?)\b", "Master's Degree", 3),
    (r"\b(b\.?\s*s\.?|b\.?\s*sc\.?|b\.?\s*e\.?|b\.?\s*tech|b\.?\s*eng|bachelor(?:'s|s)?|undergraduate)\b", "Bachelor's Degree", 2),
    (r"\b(associate(?:'s|s)?\s+degree|a\.?\s*s\.?|diploma)\b", "Associate / Diploma", 1),
]

WEIGHTS = {
    "skills": 0.45,
    "keywords": 0.25,
    "experience": 0.15,
    "ats_quality": 0.15,
}


def tokenize(text: str) -> list[str]:
    """Tokenize text while preserving tech tokens like c++, c#, node.js, ci/cd."""
    cleaned = text.lower()
    raw_tokens = re.findall(r"(?:[a-z0-9]+(?:[+#./-][a-z0-9]+)*|[a-z0-9]+[+#]*)", cleaned)
    tokens: list[str] = []
    for tok in raw_tokens:
        tok = tok.strip(".-/")
        if not tok or tok.isdigit():
            continue
        if len(tok) == 1 and tok not in {"c", "r"}:
            continue
        if tok in STOPWORDS:
            continue
        tokens.append(tok)
    return tokens


def _bigrams(tokens: list[str]) -> list[str]:
    return [f"{tokens[i]} {tokens[i + 1]}" for i in range(len(tokens) - 1)]


def _tfidf_cosine(tokens_a: list[str], tokens_b: list[str]) -> float:
    """Compute sublinear TF-IDF cosine similarity between two documents.

    Uses a 2-doc smoothed IDF blended with a mild length-normalized overlap so
    genuinely matching resumes score meaningfully higher than unrelated ones.
    """
    if not tokens_a or not tokens_b:
        return 0.0

    # Combine unigrams and bigrams (bigrams receive moderate weight via count)
    counts_a = Counter(tokens_a)
    counts_b = Counter(tokens_b)
    vocab = set(counts_a) | set(counts_b)
    if not vocab:
        return 0.0

    # In a 2-document comparison, standard binary cosine with sublinear TF
    # gives exact, interpretable semantic term alignment without collapsing shared terms.
    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for term in vocab:
        ta = 1.0 + math.log(counts_a[term]) if counts_a[term] > 0 else 0.0
        tb = 1.0 + math.log(counts_b[term]) if counts_b[term] > 0 else 0.0
        # Slight boost for multi-character domain tokens over tiny words
        idf_weight = 1.15 if len(term) >= 6 else 1.0
        va = ta * idf_weight
        vb = tb * idf_weight
        dot += va * vb
        norm_a += va * va
        norm_b += vb * vb

    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (math.sqrt(norm_a) * math.sqrt(norm_b))


def _split_jd_sections(jd_text: str) -> tuple[str, str]:
    """Split JD text into (required_text, preferred_text) heuristically."""
    preferred_match = re.search(
        r"\b(preferred|nice to have|bonus|plus|good to have|optional qualifications|desired)\b",
        jd_text,
        flags=re.IGNORECASE,
    )
    if not preferred_match:
        return jd_text, ""
    split_idx = preferred_match.start()
    return jd_text[:split_idx], jd_text[split_idx:]


def _extract_jd_years(jd_text: str) -> int | None:
    """Extract required years of experience mentioned in the job description."""
    patterns = [
        r"(?:minimum|at least|require[ds]?|with)\s+(\d{1,2})\s*\+?\s*(?:to\s+\d{1,2}\s*)?years?",
        r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?years?\s+(?:of\s+)?(?:professional\s+|relevant\s+|hands-on\s+|industry\s+|software\s+|engineering\s+|related\s+|total\s+)?experience",
        r"(\d{1,2})\s*\+\s*years?",
    ]
    candidates: list[int] = []
    for pat in patterns:
        for m in re.finditer(pat, jd_text, flags=re.IGNORECASE):
            val = int(m.group(1))
            if 1 <= val <= 20:
                candidates.append(val)
    return min(candidates) if candidates else None


def _extract_resume_years(resume_text: str) -> tuple[float | None, list[str]]:
    """Estimate candidate years of experience from explicit claims and date ranges."""
    current_year = datetime.now().year
    ranges: list[tuple[int, int]] = []
    labels: list[str] = []

    month_names = (
        r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
        r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
    )
    date_range_re = re.compile(
        rf"(?:{month_names}\.?\s+)?(19\d{{2}}|20\d{{2}})\s*(?:-|–|—|to)\s*"
        rf"(?:(?:{month_names}\.?\s+)?(19\d{{2}}|20\d{{2}})|(present|current|now|ongoing))",
        flags=re.IGNORECASE,
    )

    for m in date_range_re.finditer(resume_text):
        start_yr = int(m.group(1))
        end_raw = m.group(2)
        end_yr = current_year if m.group(3) else int(end_raw)
        if 1985 <= start_yr <= current_year and start_yr <= end_yr <= current_year + 1:
            # Skip future graduation ranges unless reasonable
            if end_yr > current_year:
                end_yr = current_year
            span = end_yr - start_yr
            # Filter out typical 4-year undergrad line only if preceded by education header? Keep simple: skip 0-length noise
            if span <= 35:
                ranges.append((start_yr, end_yr))
                end_label = "Present" if m.group(3) else str(end_yr)
                labels.append(f"{start_yr}–{end_label}")

    # Merge overlapping intervals so concurrent roles aren't double-counted.
    merged_years: float | None = None
    if ranges:
        ranges.sort()
        merged: list[list[int]] = [[ranges[0][0], ranges[0][1]]]
        for s, e in ranges[1:]:
            if s <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], e)
            else:
                merged.append([s, e])
        total = sum(max(1, e - s) if e > s else 0.5 for s, e in merged)
        merged_years = round(min(total, 40.0), 1)

    explicit_years: list[float] = []
    for m in re.finditer(
        r"\b(\d{1,2}(?:\.\d)?)\s*\+?\s*years?\s+(?:of\s+)?(?:experience|exp|in\s+software|in\s+data|developing|building|engineering)",
        resume_text,
        flags=re.IGNORECASE,
    ):
        val = float(m.group(1))
        if 0.5 <= val <= 40:
            explicit_years.append(val)

    explicit_best = max(explicit_years) if explicit_years else None

    # Deduplicate labels while preserving order
    unique_labels = list(dict.fromkeys(labels))[:8]

    if explicit_best is not None and merged_years is not None:
        return round(max(explicit_best, merged_years), 1), unique_labels
    if explicit_best is not None:
        return round(explicit_best, 1), unique_labels
    return merged_years, unique_labels


def _extract_education(text: str) -> dict:
    found: list[str] = []
    max_level = 0
    for pattern, label, level in DEGREE_PATTERNS:
        if re.search(pattern, text, flags=re.IGNORECASE):
            if label not in found:
                found.append(label)
            if level > max_level:
                max_level = level
    return {"degrees": found, "max_level": max_level}


def _check_contact_and_sections(resume_text: str) -> dict:
    email_found = bool(re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", resume_text))
    phone_found = bool(re.search(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}", resume_text))
    links_found = bool(re.search(r"(?:linkedin\.com|github\.com|gitlab\.com|portfolio|https?://)", resume_text, flags=re.IGNORECASE))

    sections_present: dict[str, bool] = {}
    for key, pat in SECTION_PATTERNS.items():
        # Prefer standalone header-like lines, falling back to whole-text match for compact resumes.
        header_pat = rf"(?im)^\s*(?:[#*•-]+\s*)?{pat}\s*:?\s*$"
        sections_present[key] = bool(re.search(header_pat, resume_text) or re.search(pat, resume_text, flags=re.IGNORECASE))

    words = resume_text.split()
    word_count = len(words)

    quantified_matches = re.findall(
        r"(?:\$\s?\d[\d,.]*(?:[kKmMbB])?|\b\d+(?:\.\d+)?%|\b\d+(?:\.\d+)?x\b|\b\d{1,3}(?:,\d{3})+\+?|\b\d+\+\s*(?:users|customers|projects|engineers|teams|apis|microservices|requests|clients))",
        resume_text,
        flags=re.IGNORECASE,
    )
    resume_words_lower = set(re.findall(r"[a-z]+", resume_text.lower()))
    strong_verbs = sorted(resume_words_lower & ACTION_VERBS)

    return {
        "email": email_found,
        "phone": phone_found,
        "links": links_found,
        "sections": sections_present,
        "word_count": word_count,
        "quantified_metrics": len(quantified_matches),
        "action_verbs_found": strong_verbs,
    }


def _score_ats(audit: dict) -> tuple[float, list[dict]]:
    checks: list[dict] = []
    score = 0.0

    # 1. Contact info (18 pts)
    if audit["email"]:
        score += 9
        checks.append({"id": "email", "label": "Email address detected", "status": "pass", "detail": "Recruiters and ATS can extract your email."})
    else:
        checks.append({"id": "email", "label": "Email address missing", "status": "fail", "detail": "Add a professional email address in the header."})

    if audit["phone"]:
        score += 5
        checks.append({"id": "phone", "label": "Phone number detected", "status": "pass", "detail": "Direct phone contact is present."})
    else:
        checks.append({"id": "phone", "label": "Phone number missing", "status": "warn", "detail": "Include a phone number so recruiters can reach you quickly."})

    if audit["links"]:
        score += 4
        checks.append({"id": "links", "label": "Profile / portfolio links", "status": "pass", "detail": "LinkedIn, GitHub, or portfolio link detected."})
    else:
        checks.append({"id": "links", "label": "No LinkedIn or GitHub link", "status": "warn", "detail": "Add LinkedIn, GitHub, or portfolio URLs to boost credibility."})

    # 2. Core sections (34 pts)
    core_sections = [("experience", "Experience", 12), ("skills", "Skills", 10), ("education", "Education", 8), ("summary", "Summary", 4)]
    for key, label, pts in core_sections:
        if audit["sections"].get(key):
            score += pts
            checks.append({"id": f"section_{key}", "label": f"{label} section present", "status": "pass", "detail": f"Standard '{label}' heading found for ATS parsing."})
        else:
            status = "fail" if key in {"experience", "skills"} else "warn"
            checks.append({"id": f"section_{key}", "label": f"{label} section missing", "status": status, "detail": f"Add a clear '{label}' heading so ATS parsers categorize it correctly."})

    # 3. Quantified achievements (22 pts)
    metrics = audit["quantified_metrics"]
    if metrics >= 5:
        score += 22
        checks.append({"id": "metrics", "label": f"Strong quantified impact ({metrics} metrics)", "status": "pass", "detail": "Numbers, percentages, and dollar figures make achievements stand out."})
    elif metrics >= 2:
        score += 13
        checks.append({"id": "metrics", "label": f"Moderate quantified impact ({metrics} metrics)", "status": "warn", "detail": "Aim for 5+ measurable outcomes (%, $, time saved, scale)."})
    else:
        score += 4 if metrics == 1 else 0
        checks.append({"id": "metrics", "label": "Few or no quantified metrics", "status": "fail", "detail": "Quantify results using percentages, revenue impact, latency drops, or user counts."})

    # 4. Action verbs (14 pts)
    verb_count = len(audit["action_verbs_found"])
    if verb_count >= 6:
        score += 14
        checks.append({"id": "verbs", "label": f"Strong action verbs ({verb_count} unique)", "status": "pass", "detail": "Bullets start with impactful, results-oriented verbs."})
    elif verb_count >= 3:
        score += 8
        checks.append({"id": "verbs", "label": f"Action verbs could be stronger ({verb_count} unique)", "status": "warn", "detail": "Use verbs like 'architected', 'optimized', 'scaled', or 'reduced'."})
    else:
        checks.append({"id": "verbs", "label": "Limited action verbs detected", "status": "fail", "detail": "Replace passive phrases ('responsible for') with strong action verbs."})

    # 5. Optimal length (12 pts)
    wc = audit["word_count"]
    if 250 <= wc <= 1200:
        score += 12
        checks.append({"id": "length", "label": f"Ideal resume length ({wc} words)", "status": "pass", "detail": "Fits cleanly in the 1–2 page ATS sweet spot."})
    elif 150 <= wc < 250 or 1200 < wc <= 1600:
        score += 7
        note = "Slightly concise — add measurable project impact." if wc < 250 else "Slightly long — trim older or less relevant bullets."
        checks.append({"id": "length", "label": f"Resume length ({wc} words)", "status": "warn", "detail": note})
    else:
        score += 3
        note = "Very short — expand experience bullets and skills." if wc < 150 else "Very long — aim to condense to 1–2 focused pages."
        checks.append({"id": "length", "label": f"Resume length ({wc} words)", "status": "fail", "detail": note})

    return round(min(100.0, score), 1), checks


def _grade_and_verdict(score: float) -> tuple[str, str]:
    if score >= 85:
        return "A", "Excellent Match"
    if score >= 72:
        return "B", "Strong Match"
    if score >= 58:
        return "C", "Moderate Match"
    if score >= 42:
        return "D", "Needs Tailoring"
    return "F", "Low Match"


def _build_recommendations(
    missing_skills: list[dict],
    matched_skills: list[dict],
    jd_years: int | None,
    resume_years: float | None,
    audit: dict,
    jd_edu: dict,
    resume_edu: dict,
    keyword_score: float,
) -> list[dict]:
    recs: list[dict] = []

    req_missing = [s["name"] for s in missing_skills if s["priority"] == "required"]
    pref_missing = [s["name"] for s in missing_skills if s["priority"] == "preferred"]

    if req_missing:
        top = ", ".join(req_missing[:5])
        recs.append(
            {
                "priority": "high",
                "category": "Missing Required Skills",
                "title": f"Add evidence for {len(req_missing)} key required skill{'s' if len(req_missing) != 1 else ''}",
                "action": f"If you have hands-on experience with {top}, weave them into your Skills section and at least one concrete Experience bullet.",
                "impact": "+10–25 pts",
            }
        )

    if pref_missing:
        top_pref = ", ".join(pref_missing[:4])
        recs.append(
            {
                "priority": "medium",
                "category": "Preferred Skills",
                "title": "Highlight bonus qualifications if applicable",
                "action": f"Mention relevant familiarity or side projects involving {top_pref} to stand out among shortlisted applicants.",
                "impact": "+4–8 pts",
            }
        )

    if keyword_score < 60:
        recs.append(
            {
                "priority": "high",
                "category": "Keyword Alignment",
                "title": "Mirror the job description's exact phrasing",
                "action": "Align your Summary and top 3–4 experience bullets with the JD's terminology for responsibilities, architecture, and business outcomes.",
                "impact": "+6–14 pts",
            }
        )

    if audit["quantified_metrics"] < 4:
        recs.append(
            {
                "priority": "high",
                "category": "Impact & Metrics",
                "title": "Quantify your accomplishments",
                "action": "Use the XYZ formula ('Accomplished X as measured by Y by doing Z'). Example: 'Reduced API p95 latency by 38% across 2M daily requests.'",
                "impact": "+5–10 pts",
            }
        )

    if jd_years is not None and resume_years is not None and resume_years < jd_years:
        gap = round(jd_years - resume_years, 1)
        recs.append(
            {
                "priority": "medium",
                "category": "Experience Gap",
                "title": f"Bridge the ~{gap:g}-year experience gap",
                "action": "Emphasize high-ownership projects, technical leadership, open-source contributions, or internships with clear date ranges.",
                "impact": "Positioning",
            }
        )
    elif jd_years is not None and resume_years is None:
        recs.append(
            {
                "priority": "medium",
                "category": "Dates & Timeline",
                "title": "Add explicit employment date ranges",
                "action": "Use consistent 'MMM YYYY – MMM YYYY' or 'YYYY – Present' dates next to each role so ATS tools calculate your tenure accurately.",
                "impact": "+4–8 pts",
            }
        )

    missing_sections = [
        label for key, label in [("summary", "Summary"), ("skills", "Skills"), ("experience", "Experience"), ("education", "Education"), ("projects", "Projects")]
        if not audit["sections"].get(key)
    ]
    if missing_sections:
        recs.append(
            {
                "priority": "medium" if any(s in {"Skills", "Experience"} for s in missing_sections) else "low",
                "category": "Structure & ATS",
                "title": f"Add missing section heading{'s' if len(missing_sections) != 1 else ''}",
                "action": f"Include clear, standard headings for: {', '.join(missing_sections)}. Avoid multi-column tables or graphics that confuse ATS parsers.",
                "impact": "+3–8 pts",
            }
        )

    if not audit["links"]:
        recs.append(
            {
                "priority": "low",
                "category": "Contact & Credibility",
                "title": "Include GitHub, LinkedIn, or portfolio links",
                "action": "Add clickable profile URLs in your resume header so hiring managers can quickly verify projects and background.",
                "impact": "+2–4 pts",
            }
        )

    if jd_edu["max_level"] > resume_edu["max_level"] and jd_edu["degrees"]:
        recs.append(
            {
                "priority": "low",
                "category": "Education",
                "title": "Clarify education or equivalent credentials",
                "action": f"The job mentions {', '.join(jd_edu['degrees'])}. List your degree, relevant coursework, or industry certifications clearly.",
                "impact": "Screening",
            }
        )

    if not recs and matched_skills:
        recs.append(
            {
                "priority": "low",
                "category": "Polish",
                "title": "Fine-tune for the hiring manager",
                "action": "Your alignment is already strong! Double-check typos, tailor the opening summary line to the exact job title, and put your most relevant bullet first.",
                "impact": "Final polish",
            }
        )

    return recs


def _build_summary_template(matched_skills: list[dict], missing_skills: list[dict], resume_years: float | None, jd_years: int | None) -> str:
    years_phrase = f"{resume_years:g}+ years of" if resume_years else "hands-on"
    top_matched = [s["name"] for s in matched_skills[:5]]
    req_missing = [s["name"] for s in missing_skills if s["priority"] == "required"][:2]

    core_str = ", ".join(top_matched) if top_matched else "modern software engineering"
    sentence = (
        f"Results-driven professional with {years_phrase} experience specializing in {core_str}. "
        f"Proven track record of delivering scalable, measurable outcomes in cross-functional teams."
    )
    if req_missing:
        sentence += f" [Optional if true: add concrete experience with {' and '.join(req_missing)}.]"
    elif jd_years and resume_years and resume_years >= jd_years:
        sentence += " Ready to contribute immediately and drive impact from day one."
    return sentence


def analyze_resume(resume_text: str, jd_text: str) -> dict:
    """Analyze resume compatibility against a job description.

    Returns a JSON-serializable report dictionary.
    """
    resume_clean = (resume_text or "").strip()
    jd_clean = (jd_text or "").strip()

    if len(resume_clean) < 20:
        raise ValueError("Please provide at least 20 characters of resume text.")
    if len(jd_clean) < 20:
        raise ValueError("Please provide at least 20 characters of job description text.")

    # 1. Skill extraction & priority classification
    req_text, pref_text = _split_jd_sections(jd_clean)
    jd_skills_all = extract_skills(jd_clean)
    jd_skills_req = extract_skills(req_text)
    jd_skills_pref = extract_skills(pref_text) if pref_text else {}
    resume_skills = extract_skills(resume_clean)

    matched_skills: list[dict] = []
    missing_skills: list[dict] = []
    bonus_skills: list[dict] = []

    weighted_total = 0.0
    weighted_hit = 0.0

    for skill, info in jd_skills_all.items():
        in_req = skill in jd_skills_req
        in_pref = skill in jd_skills_pref and not in_req
        priority = "preferred" if in_pref else "required"
        weight = 0.65 if priority == "preferred" else (1.0 + min(0.5, 0.15 * (info["count"] - 1)))
        weighted_total += weight

        if skill in resume_skills:
            weighted_hit += weight
            matched_skills.append(
                {
                    "name": skill,
                    "category": info["category"],
                    "priority": priority,
                    "jd_count": info["count"],
                    "resume_count": resume_skills[skill]["count"],
                }
            )
        else:
            missing_skills.append(
                {
                    "name": skill,
                    "category": info["category"],
                    "priority": priority,
                    "jd_count": info["count"],
                    "resume_count": 0,
                }
            )

    for skill, info in resume_skills.items():
        if skill not in jd_skills_all:
            bonus_skills.append(
                {
                    "name": skill,
                    "category": info["category"],
                    "resume_count": info["count"],
                }
            )

    matched_skills.sort(key=lambda s: (0 if s["priority"] == "required" else 1, -s["jd_count"], s["name"]))
    missing_skills.sort(key=lambda s: (0 if s["priority"] == "required" else 1, -s["jd_count"], s["name"]))
    bonus_skills.sort(key=lambda s: (-s["resume_count"], s["name"]))

    # 2. Keyword & TF-IDF similarity
    resume_tokens = tokenize(resume_clean)
    jd_tokens = tokenize(jd_clean)
    resume_counts = Counter(resume_tokens)
    jd_counts = Counter(jd_tokens)

    cosine_sim = _tfidf_cosine(resume_tokens, jd_tokens)

    top_jd_terms = jd_counts.most_common(22)
    keyword_breakdown: list[dict] = []
    kw_hits = 0
    for term, jd_freq in top_jd_terms:
        res_freq = resume_counts.get(term, 0)
        if res_freq > 0:
            kw_hits += 1
        keyword_breakdown.append(
            {
                "term": term,
                "jd_count": jd_freq,
                "resume_count": res_freq,
                "matched": res_freq > 0,
            }
        )

    term_coverage = (kw_hits / len(top_jd_terms)) if top_jd_terms else cosine_sim
    # Scale cosine similarity smoothly since real docs typically sit in 0.15–0.75
    scaled_cosine = min(1.0, cosine_sim / 0.65)
    keyword_score = round(min(100.0, (0.55 * scaled_cosine + 0.45 * term_coverage) * 100.0), 1)

    if weighted_total > 0:
        skills_score = round((weighted_hit / weighted_total) * 100.0, 1)
    else:
        # If JD mentions no catalogued technical/soft skills, rely on keyword coverage
        skills_score = keyword_score

    # 3. Category breakdown
    category_stats: dict[str, dict] = {}
    for s in matched_skills:
        cat = s["category"]
        category_stats.setdefault(cat, {"category": cat, "matched": 0, "total": 0})
        category_stats[cat]["matched"] += 1
        category_stats[cat]["total"] += 1
    for s in missing_skills:
        cat = s["category"]
        category_stats.setdefault(cat, {"category": cat, "matched": 0, "total": 0})
        category_stats[cat]["total"] += 1

    categories = []
    for data in category_stats.values():
        pct = round((data["matched"] / data["total"]) * 100.0, 1) if data["total"] else 0.0
        categories.append({**data, "percentage": pct})
    categories.sort(key=lambda c: (-c["total"], -c["percentage"], c["category"]))

    # 4. Experience & education alignment
    jd_years = _extract_jd_years(jd_clean)
    resume_years, date_ranges = _extract_resume_years(resume_clean)

    if jd_years is None:
        exp_score = 90.0 if resume_years is not None else 75.0
        exp_status = "No explicit minimum listed"
    elif resume_years is None:
        exp_score = 45.0
        exp_status = "Dates or years not detected"
    elif resume_years >= jd_years:
        exp_score = 100.0
        exp_status = "Meets or exceeds requirement"
    else:
        ratio = resume_years / jd_years
        exp_score = round(max(20.0, ratio * 92.0), 1)
        exp_status = f"~{round(jd_years - resume_years, 1):g} yrs below requirement"

    jd_edu = _extract_education(jd_clean)
    resume_edu = _extract_education(resume_clean)

    # 5. ATS & quality checks
    audit = _check_contact_and_sections(resume_clean)
    ats_score, ats_checks = _score_ats(audit)

    # 6. Composite score
    overall = round(
        skills_score * WEIGHTS["skills"]
        + keyword_score * WEIGHTS["keywords"]
        + exp_score * WEIGHTS["experience"]
        + ats_score * WEIGHTS["ats_quality"],
        1,
    )
    overall = max(0.0, min(100.0, overall))
    grade, verdict = _grade_and_verdict(overall)

    recommendations = _build_recommendations(
        missing_skills=missing_skills,
        matched_skills=matched_skills,
        jd_years=jd_years,
        resume_years=resume_years,
        audit=audit,
        jd_edu=jd_edu,
        resume_edu=resume_edu,
        keyword_score=keyword_score,
    )

    summary_template = _build_summary_template(matched_skills, missing_skills, resume_years, jd_years)

    # Top matching bigrams for insight strip
    jd_bigrams = Counter(_bigrams(jd_tokens))
    res_bigrams = Counter(_bigrams(resume_tokens))
    matched_phrases = [p for p, c in jd_bigrams.most_common(15) if c >= 1 and res_bigrams.get(p, 0) >= 1][:6]

    return {
        "overall_score": overall,
        "grade": grade,
        "verdict": verdict,
        "scores": {
            "skills": skills_score,
            "keywords": keyword_score,
            "experience": round(exp_score, 1),
            "ats_quality": ats_score,
        },
        "weights": {k: int(v * 100) for k, v in WEIGHTS.items()},
        "similarity": {
            "cosine": round(cosine_sim * 100.0, 1),
            "top_term_coverage": round(term_coverage * 100.0, 1),
            "matched_terms": kw_hits,
            "total_terms": len(top_jd_terms),
        },
        "skills": {
            "matched": matched_skills,
            "missing": missing_skills,
            "bonus": bonus_skills[:20],
            "total_jd_skills": len(jd_skills_all),
            "total_matched": len(matched_skills),
        },
        "categories": categories,
        "keywords": keyword_breakdown,
        "matched_phrases": matched_phrases,
        "experience": {
            "jd_required_years": jd_years,
            "resume_detected_years": resume_years,
            "date_ranges": date_ranges,
            "status": exp_status,
        },
        "education": {
            "jd_degrees": jd_edu["degrees"],
            "resume_degrees": resume_edu["degrees"],
            "meets_requirement": (jd_edu["max_level"] == 0) or (resume_edu["max_level"] >= jd_edu["max_level"]),
        },
        "ats": {
            "score": ats_score,
            "word_count": audit["word_count"],
            "jd_word_count": len(jd_clean.split()),
            "quantified_metrics": audit["quantified_metrics"],
            "action_verbs_count": len(audit["action_verbs_found"]),
            "action_verbs": audit["action_verbs_found"][:12],
            "checks": ats_checks,
        },
        "recommendations": recommendations,
        "summary_template": summary_template,
        "analyzed_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
    }
