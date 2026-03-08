from typing import Any, Dict, List, Set, Tuple
import re

ACTION_VERBS: List[str] = [
    "Led",
    "Built",
    "Designed",
    "Implemented",
    "Optimized",
    "Improved",
    "Reduced",
    "Increased",
]

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
TOKEN_SPLIT = re.compile(r"[^a-z0-9+#+]+")
STOPWORDS: Set[str] = set(
    [
        "the","and","for","with","you","your","our","their","are","was","were","this","that","from","into","over","via","able","will","shall","can","may","must","should","could","would","have","has","had","but","not","all","any","each","every","more","most","other","some","such","no","nor","only","own","same","so","than","too","very","of","in","on","to","by","as","is","be","an","a","at","or","it","we","i"
    ]
)


def split_sentences(text: str) -> List[str]:
    if not text:
        return []
    parts = SENTENCE_SPLIT.split(text.strip())
    # Also split on newlines for resumes
    out: List[str] = []
    for p in parts:
        out.extend([s.strip() for s in p.split("\n") if s.strip()])
    return [s for s in out if len(s) > 2]


def normalize_tokens(text: str) -> List[str]:
    text = text.lower()
    raw = TOKEN_SPLIT.split(text)
    tokens = [t for t in raw if t and t not in STOPWORDS and len(t) > 2]
    return tokens


def keyword_set(text: str) -> Set[str]:
    return set(normalize_tokens(text))


def jaccard(a: Set[str], b: Set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    if union == 0:
        return 0.0
    return inter / union


def extract_resume_bullets(resume_text: str) -> List[str]:
    lines = [l.strip(" -\t") for l in resume_text.splitlines()]
    bullets = [l for l in lines if l]
    if not bullets:
        bullets = split_sentences(resume_text)
    # Deduplicate while preserving order
    seen: Set[str] = set()
    uniq: List[str] = []
    for b in bullets:
        if b not in seen:
            uniq.append(b)
            seen.add(b)
    return uniq[:50]


def top_matches(resume_bullets: List[str], job_text: str, top_k: int = 6) -> List[Tuple[str, float]]:
    job_sents = split_sentences(job_text)
    job_kw = [keyword_set(s) for s in job_sents]
    if not job_kw:
        job_kw = [keyword_set(job_text)]
    scored: List[Tuple[str, float]] = []
    for b in resume_bullets:
        bk = keyword_set(b)
        score = 0.0
        for jk in job_kw:
            score = max(score, jaccard(bk, jk))
        scored.append((b, score))
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:top_k]


def synthesize_bullets(matches: List[Tuple[str, float]], job_keywords: List[str]) -> List[str]:
    out: List[str] = []
    for i, (bullet, score) in enumerate(matches):
        verb = ACTION_VERBS[i % len(ACTION_VERBS)]
        # Emphasize 1-2 job keywords per bullet
        extras = ", ".join(job_keywords[i*2:(i*2)+2]) if job_keywords else "role requirements"
        out.append(f"{verb} {bullet} — aligned to {extras}.")
    return out


def summarize(job_text: str, matches: List[Tuple[str, float]]) -> str:
    top_terms = list(keyword_set(job_text))[:8]
    return "Experienced professional aligned to: " + ", ".join(top_terms)


def build_cover_letter(job_text: str, matches: List[Tuple[str, float]]) -> Tuple[str, str]:
    highlights = [m[0] for m in matches[:3]]
    lines = [
        "Dear Hiring Team,",
        "",
        "I'm excited to apply for this role. My background aligns with your needs.",
        "Highlights:",
    ] + [f"- {h}" for h in highlights] + [
        "",
        "I collaborate effectively, deliver outcomes, and continuously improve processes.",
        "Sincerely,",
        "Your Name",
    ]
    plain = "\n".join(lines)
    html = "<div>" + "".join(f"<p>{re.sub(r'&', '&amp;', line)}</p>" if not line.startswith('- ') else f"<p>{line}</p>" for line in lines) + "</div>"
    return plain, html


def tailor_resume(resume_text: str, job_text: str) -> Dict[str, Any]:
    bullets = extract_resume_bullets(resume_text)
    matches = top_matches(bullets, job_text, top_k=8)
    job_keywords = list(keyword_set(job_text))[:10]

    synthesized = synthesize_bullets(matches, job_keywords)
    summary = summarize(job_text, matches)

    resume_plain = summary + "\n\n" + "\n".join(f"- {b}" for b in synthesized)
    resume_html = (
        "<div>"
        + f"<h2>Professional Summary</h2><p>{summary}</p>"
        + "<h3>Key Highlights</h3><ul>"
        + "".join(f"<li>{b}</li>" for b in synthesized)
        + "</ul></div>"
    )

    cl_plain, cl_html = build_cover_letter(job_text, matches)

    return {
        "resume": {"html": resume_html, "text": resume_plain},
        "cover_letter": {"html": cl_html, "text": cl_plain},
        "matches": [{"bullet": b, "score": s} for (b, s) in matches],
    }
