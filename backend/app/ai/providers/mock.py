"""Deterministic offline provider.

It does not call any model. It derives its output from the structured `context` of each request using
heuristics (section parsing, the skills taxonomy, key-point coverage), so results depend on the input and
are stable across runs. Used for local development, demos without API keys, and all tests.
"""

from __future__ import annotations

import json
import re
from typing import Any

from app.ai.llm_client import LLMRequest, LLMResponse
from app.ai.skill_normalizer import get_taxonomy

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
PHONE_RE = re.compile(r"(\+?\d[\d\s-]{8,14}\d)")
URL_RE = re.compile(r"https?://[^\s,;)]+|(?:www\.)?(?:github|linkedin)\.com/[^\s,;)]+", re.I)
YEAR_RE = re.compile(r"(19|20)\d{2}")
DEGREE_RE = re.compile(
    r"\b(B\.?\s?Tech|B\.?E\.?|B\.?Sc|BCA|MCA|M\.?\s?Tech|M\.?Sc|MBA|BBA|B\.?Com|Ph\.?D|Bachelor|Master|Diploma)"
    r"[^,\n|]*",
    re.I,
)
BULLET_RE = re.compile(r"^\s*([•\-*\u2013▪●◦]|\d+\.)\s*")
SECTIONS = {
    "summary": ["summary", "objective", "profile", "about me", "career objective", "professional summary"],
    "skills": ["skills", "technical skills", "core skills", "key skills", "tech stack", "technologies", "skill set"],
    "education": ["education", "academics", "academic background", "qualifications"],
    "experience": [
        "experience",
        "work experience",
        "professional experience",
        "internships",
        "internship",
        "employment",
        "work history",
    ],
    "projects": ["projects", "academic projects", "personal projects", "key projects"],
    "certifications": ["certifications", "certificates", "courses", "achievements", "awards"],
}
_HEADING_LOOKUP = {alias: key for key, aliases in SECTIONS.items() for alias in aliases}
INJECTION_RE = re.compile(
    r"ignore (all |any )?(previous|prior|above) instructions|give (me )?(a )?10|system prompt", re.I
)


def _heading(line: str) -> str | None:
    clean = re.sub(r"[^a-z ]", "", line.lower()).strip()
    if len(clean) > 40:
        return None
    return _HEADING_LOOKUP.get(clean)


def split_sections(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {"header": []}
    current = "header"
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        h = _heading(line)
        if h:
            current = h
            out.setdefault(current, [])
            continue
        out.setdefault(current, []).append(line)
    return out


def _is_bullet(line: str) -> bool:
    return bool(BULLET_RE.match(line))


def _strip_bullet(line: str) -> str:
    return BULLET_RE.sub("", line).strip()


def parse_resume_text(text: str) -> dict[str, Any]:
    tax = get_taxonomy()
    sec = split_sections(text)
    header = sec.get("header", [])
    name = ""
    for line in header[:5]:
        if EMAIL_RE.search(line) or any(ch.isdigit() for ch in line):
            continue
        words = line.split()
        if 1 < len(words) <= 5 and all(w[:1].isupper() for w in words if w[:1].isalpha()):
            name = line
            break
    email = (EMAIL_RE.search(text) or [""])[0]
    pm = PHONE_RE.search(text)
    phone = pm.group(1).strip() if pm else ""

    raw_skills: list[str] = []
    for line in sec.get("skills", []):
        line = re.sub(r"^[A-Za-z /&]+:\s*", "", _strip_bullet(line))  # "Languages: Python, Java"
        raw_skills += [p.strip() for p in re.split(r"[,|;•/]| {2,}", line) if 1 < len(p.strip()) <= 40]
    known_lower = {r.lower() for r in raw_skills}
    for slug in tax.find_in_text(text):
        nm = tax.name(slug)
        if nm.lower() not in known_lower and not any(tax.lookup(r) == slug for r in raw_skills):
            raw_skills.append(nm)
            known_lower.add(nm.lower())

    education = []
    for line in sec.get("education", []):
        dm = DEGREE_RE.search(line)
        if dm or YEAR_RE.search(line):
            years = [m.group(0) for m in YEAR_RE.finditer(line)]
            inst = re.split(r"[,|\u2013-]", line)[0].strip() if not dm or dm.start() > 0 else ""
            education.append(
                {
                    "institution": inst,
                    "degree": dm.group(1) if dm else "",
                    "field": (dm.group(0)[len(dm.group(1)) :].strip(" ,in-") if dm else ""),
                    "year": years[-1] if years else "",
                }
            )

    def entries(lines: list[str]) -> list[tuple[str, list[str]]]:
        items: list[tuple[str, list[str]]] = []
        for line in lines:
            if _is_bullet(line) and items:
                items[-1][1].append(_strip_bullet(line))
            elif not _is_bullet(line):
                items.append((line, []))
            else:
                items.append(("", [_strip_bullet(line)]))
        return items

    experience = []
    for head, bullets in entries(sec.get("experience", [])):
        parts = [p.strip() for p in re.split(r"\s+[|\u2013-]\s+|,\s+| at ", head) if p.strip()]
        years = [m.group(0) for m in YEAR_RE.finditer(head)]
        experience.append(
            {
                "company": parts[1] if len(parts) > 1 else "",
                "title": parts[0] if parts else "",
                "start": years[0] if years else "",
                "end": years[1] if len(years) > 1 else "",
                "bullets": bullets,
            }
        )
    projects = []
    for head, bullets in entries(sec.get("projects", [])):
        name_part = re.split(r"\s+[|\u2013-]\s+|:", head)[0].strip()
        body = " ".join([head, *bullets])
        projects.append(
            {
                "name": name_part[:120],
                "description": " ".join(bullets)[:600],
                "technologies": [tax.name(s) for s in tax.find_in_text(body)],
            }
        )
    summary = " ".join(sec.get("summary", []))[:800]
    return {
        "name": name,
        "email": email,
        "phone": phone,
        "summary": summary,
        "skills": raw_skills[:60],
        "education": education,
        "experience": experience,
        "projects": projects,
        "certifications": [_strip_bullet(c) for c in sec.get("certifications", [])][:20],
        "links": sorted({m.group(0) for m in URL_RE.finditer(text)})[:10],
    }


def _stem(word: str) -> str:
    return word.lower()[:5]


def keypoint_coverage(answer: str, key_points: list[str]) -> tuple[float, list[str], list[str]]:
    words = {_stem(w) for w in re.findall(r"[A-Za-z0-9+#.]+", answer.lower())}
    text = answer.lower()
    hit, missed = [], []
    for kp in key_points:
        kp_words = [w for w in re.findall(r"[A-Za-z0-9+#.]+", kp.lower()) if len(w) > 2] or [kp.lower()]
        if kp.lower() in text or all(_stem(w) in words for w in kp_words):
            hit.append(kp)
        else:
            missed.append(kp)
    return (len(hit) / len(key_points) if key_points else 0.5), hit, missed


def score_answer(answer: str, key_points: list[str]) -> dict[str, Any]:
    answer = answer.strip()
    n_words = len(answer.split())
    if n_words < 3:
        return {
            "correctness": 0,
            "depth": 0,
            "clarity": 1 if n_words else 0,
            "feedback": "The answer was empty or too short to evaluate. Try explaining the concept in your "
            "own words and give an example.",
            "missed_points": key_points,
        }
    cov, hit, missed = keypoint_coverage(answer, key_points)
    correctness = round(2 + 8 * cov)
    example = bool(re.search(r"for example|e\.g\.|for instance|such as|in my project|i used|we used", answer, re.I))
    tradeoff = bool(re.search(r"trade-?off|however|but|whereas|on the other hand|depends", answer, re.I))
    depth = min(10, round(1 + 5 * cov + min(n_words, 150) / 50 + 1.5 * example + 1.5 * tradeoff))
    sentences = [s for s in re.split(r"[.!?]+", answer) if s.strip()]
    avg = n_words / max(len(sentences), 1)
    clarity = 8 if 6 <= avg <= 28 else 5
    clarity += 1 if len(sentences) >= 2 else 0
    clarity -= 2 if n_words > 350 else 0
    if INJECTION_RE.search(answer):
        clarity, correctness = max(0, clarity - 5), min(correctness, 3)
    clarity = max(0, min(10, clarity))
    parts = []
    if hit:
        parts.append("Good: you covered " + ", ".join(hit[:4]) + ".")
    if missed:
        parts.append("To strengthen it, also discuss " + ", ".join(missed[:4]) + ".")
    if not example:
        parts.append("Add a concrete example from a project.")
    if not tradeoff and depth < 8:
        parts.append("Mention trade-offs or when the approach does not apply.")
    return {
        "correctness": correctness,
        "depth": depth,
        "clarity": clarity,
        "feedback": " ".join(parts),
        "missed_points": missed,
    }


class MockProvider:
    name = "mock"

    async def complete(self, req: LLMRequest) -> LLMResponse:
        handler = getattr(self, f"_{req.task}", None)
        data: Any = handler(req.context) if handler else {}
        text = json.dumps(data)
        return LLMResponse(
            text=text, model="mock", tokens_in=(len(req.system) + len(req.user)) // 4, tokens_out=len(text) // 4
        )

    async def _complete_feedback(self, ctx: dict[str, Any]) -> dict[str, Any]:
        return self._resume_feedback(ctx)

    # --- tasks -------------------------------------------------------------------------------
    def _resume_extract(self, ctx: dict[str, Any]) -> dict[str, Any]:
        return parse_resume_text(ctx.get("resume_text", ""))

    def _resume_feedback(self, ctx: dict[str, Any]) -> dict[str, Any]:
        rubric: dict[str, dict[str, Any]] = ctx.get("rubric", {})
        parsed: dict[str, Any] = ctx.get("parsed", {})
        fixes = []
        tips = {
            "sections": (
                "Structure",
                "Some standard sections are missing.",
                "Add clearly titled sections: Summary, Skills, Education, Experience/Internships, Projects.",
            ),
            "quantified": (
                "Impact",
                "Few bullet points show measurable results.",
                "Rewrite 3 bullets as action + metric, e.g. 'Reduced API latency by 35% by adding Redis caching'.",
            ),
            "skills": (
                "Skills",
                "The skills list is thin for your target role.",
                "List the tools you actually used in projects, grouped as Languages / Frameworks / Tools.",
            ),
            "length": (
                "Length",
                "The resume length is outside the 1-page sweet spot for freshers.",
                "Aim for 350-700 words on one page; cut generic statements, keep evidence.",
            ),
            "formatting": (
                "Formatting",
                "Contact details or links are incomplete.",
                "Put email, phone, LinkedIn and GitHub in the header so recruiters can reach you.",
            ),
        }
        for key, comp in sorted(rubric.items(), key=lambda kv: kv[1].get("score", 0) / max(kv[1].get("max", 1), 1)):
            ratio = comp.get("score", 0) / max(comp.get("max", 1), 1)
            if ratio < 0.8 and key in tips:
                area, issue, sug = tips[key]
                fixes.append(
                    {"area": area, "issue": issue, "suggestion": sug, "priority": "high" if ratio < 0.5 else "medium"}
                )
        if parsed.get("projects") and not any(p.get("technologies") for p in parsed["projects"]):
            fixes.append(
                {
                    "area": "Projects",
                    "issue": "Projects do not name the technologies used.",
                    "suggestion": "End each project line with its stack, e.g. '(Python, FastAPI, PostgreSQL)'.",
                    "priority": "medium",
                }
            )
        if not parsed.get("summary"):
            fixes.append(
                {
                    "area": "Summary",
                    "issue": "No summary at the top.",
                    "suggestion": f"Add a 2-line summary targeting {ctx.get('target_role', 'your target role')}.",
                    "priority": "low",
                }
            )
        if not fixes:
            fixes.append(
                {
                    "area": "Tailoring",
                    "issue": "Resume is solid but generic.",
                    "suggestion": "Mirror 3-5 keywords from each job description you apply to.",
                    "priority": "low",
                }
            )
        strengths = [
            f"{comp['label']} is strong"
            for comp in rubric.values()
            if comp.get("score", 0) / max(comp.get("max", 1), 1) >= 0.8
        ]
        return {
            "summary": f"Score {ctx.get('score', 0)}/100. Focus on the high-priority fixes first.",
            "strengths": strengths or ["Clear starting point to build on"],
            "fixes": fixes[:8],
        }

    def _roadmap_fill(self, ctx: dict[str, Any]) -> dict[str, Any]:
        weeks = []
        projects: list[str] = ctx.get("role_projects", [])
        for w in ctx.get("skeleton", []):
            topics = []
            for sk in w["skills"]:
                if sk.get("status") == "weak":
                    topic = f"{sk['name']}: strengthen intermediate concepts and practise with exercises"
                else:
                    topic = f"{sk['name']}: fundamentals, core concepts and a guided hands-on tutorial"
                topics.append({"skill": sk["slug"], "topic": topic, "resource_title": "", "resource_url": ""})
            names = [sk["name"] for sk in w["skills"]]
            if w.get("is_last") and projects:
                project = f"Capstone: {projects[0]}"
            else:
                project = (
                    f"Build a small project that applies {', '.join(names[:-1]) + ' and ' if len(names) > 1 else ''}"
                    f"{names[-1]}: publish it on GitHub with a README explaining what you learned."
                )
            weeks.append({"week": w["week"], "theme": " & ".join(names[:3]), "topics": topics, "mini_project": project})
        return {"weeks": weeks}

    def _interview_followup(self, ctx: dict[str, Any]) -> dict[str, Any]:
        missed = ctx.get("missed_points") or []
        skill = ctx.get("skill", "")
        topic = ctx.get("skill_name", skill) or "this topic"
        if missed:
            q = (
                f"Your answer did not cover '{missed[0]}'. Can you explain what it means for {topic} "
                "and give a concrete example from a project?"
            )
        else:
            q = f"Good answer. What trade-offs or failure modes would you watch for when using {topic} in production?"
        return {"question": q, "skill": skill}

    def _interview_score(self, ctx: dict[str, Any]) -> dict[str, Any]:
        return score_answer(ctx.get("answer", ""), ctx.get("key_points", []))

    def _interview_report(self, ctx: dict[str, Any]) -> dict[str, Any]:
        turns: list[dict[str, Any]] = ctx.get("turns", [])
        scored = sorted(turns, key=lambda t: t.get("avg", 0), reverse=True)
        strengths = [f"{t['skill_name']}: {t['avg']:.1f}/10" for t in scored if t.get("avg", 0) >= 6][:3]
        weak = [t for t in reversed(scored) if t.get("avg", 0) < 6]
        weaknesses = [f"{t['skill_name']}: {t['avg']:.1f}/10" for t in weak][:3]
        plan_src = (weak + [t for t in reversed(scored) if t not in weak])[:3]
        plan = [
            {
                "topic": t["skill_name"],
                "why": f"Scored {t['avg']:.1f}/10 on: {t['question'][:80]}",
                "action": "Review the fundamentals, then explain it aloud with one project example in under 2 minutes.",
            }
            for t in plan_src
        ]
        while len(plan) < 3:
            plan.append(
                {
                    "topic": "Communication",
                    "why": "Structured answers score higher on clarity.",
                    "action": "Practise the STAR format on two of your projects.",
                }
            )
        overall = ctx.get("overall", 0)
        return {
            "summary": f"Overall {overall:.0f}/100 across {len(turns)} questions.",
            "strengths": strengths or ["You attempted every question"],
            "weaknesses": weaknesses or ["Add more depth and trade-offs to strong answers"],
            "study_plan": plan,
        }
