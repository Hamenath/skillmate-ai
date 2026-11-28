import json, re, random, sys, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from skills_src import S
from roles_src import ROLES, PREREQS, DOCS
from questions_src import Q

OUT = Path(__file__).resolve().parents[2] / "data"

def slugify(name):
    s = name.lower().replace("c++", "cpp").replace("c#", "csharp").replace("f#", "fsharp").replace(".js", "-js").replace("&", " ")
    s = s.replace(".net", "dotnet").replace("/", "-")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s

skills = []
seen_alias = {}
for name, cat, aliases in S:
    slug = slugify(name)
    keys = {name.lower(), slug}
    al = []
    for a in aliases:
        a = a.lower().strip()
        if a in keys or a in al:
            continue
        al.append(a)
    for k in list(keys) + al:
        if k in seen_alias and seen_alias[k] != slug:
            raise SystemExit(f"alias collision {k}: {seen_alias[k]} vs {slug}")
        seen_alias[k] = slug
    skills.append({"slug": slug, "name": name, "category": cat, "aliases": al})
slugs = {s["slug"] for s in skills}
assert len(slugs) == len(skills), "dup slug"
print("skills", len(skills))
assert len(skills) >= 300

def q(s):
    return urllib.parse.quote_plus(s)

name_of = {s["slug"]: s["name"] for s in skills}
roles = []
for slug, title, desc, weights, projects in ROLES:
    for k in weights:
        assert k in slugs, (slug, k)
    total = sum(weights.values())
    norm = {k: round(v * 100 / total, 2) for k, v in weights.items()}
    diff = round(100 - sum(norm.values()), 2)
    top = max(norm, key=norm.get)
    norm[top] = round(norm[top] + diff, 2)
    prereq = {k: [p for p in PREREQS.get(k, []) if p in weights] for k in weights}
    prereq = {k: v for k, v in prereq.items() if v}
    resources = {}
    for k in weights:
        nm = name_of[k]
        lst = [{"title": t, "url": u, "type": "curated"} for t, u in DOCS.get(k, [])]
        lst.append({"title": f"freeCodeCamp articles: {nm}", "url": f"https://www.freecodecamp.org/news/search/?query={q(nm)}", "type": "search"})
        lst.append({"title": f"YouTube: {nm} tutorial for beginners", "url": f"https://www.youtube.com/results?search_query={q(nm + ' tutorial for beginners')}", "type": "search"})
        if len(lst) < 3 or not DOCS.get(k):
            lst.append({"title": f"Class Central free courses: {nm}", "url": f"https://www.classcentral.com/search?q={q(nm)}&free=true", "type": "search"})
        assert len(lst) >= 3
        resources[k] = lst
    assert len(projects) >= 2
    roles.append({"slug": slug, "title": title, "description": desc, "required_skills": norm,
                  "prerequisites": prereq, "resources": resources, "mini_projects": projects})
    assert abs(sum(norm.values()) - 100) < 0.01, slug
print("roles", len(roles))

# check prereq graph is acyclic per role
for r in roles:
    g = r["prerequisites"]
    state = {}
    def visit(n):
        if state.get(n) == 1: raise SystemExit(f"cycle at {n} in {r['slug']}")
        if state.get(n) == 2: return
        state[n] = 1
        for p in g.get(n, []): visit(p)
        state[n] = 2
    for n in r["required_skills"]: visit(n)

(OUT / "questions").mkdir(parents=True, exist_ok=True)
for role_slug, qs in Q.items():
    assert role_slug in {r["slug"] for r in roles}, role_slug
    assert len(qs) >= 15, (role_slug, len(qs))
    items = []
    for i, (sk, diff, text, kp) in enumerate(qs, 1):
        assert sk in slugs, (role_slug, sk)
        items.append({"id": f"{role_slug}-{i:02d}", "skill": sk, "difficulty": diff, "question": text, "key_points": kp})
    (OUT / "questions" / f"{role_slug}.json").write_text(json.dumps({"role": role_slug, "questions": items}, indent=2) + "\n")
assert set(Q) == {r["slug"] for r in roles}, set(r["slug"] for r in roles) - set(Q)
print("question files", len(Q), "total", sum(len(v) for v in Q.values()))

# Sample jobs
random.seed(42)
companies = ["Nimbus Analytics", "Kaveri Labs", "Tarang Systems", "BrightPeak Software", "Indigo Byte", "Saffron Cloud",
             "Monsoon Data Co", "Vyom Technologies", "Lotus Fintech", "Banyan Health Tech", "Coral Retail Tech",
             "Peacock Mobility", "Ganga AI", "Deccan Devworks", "Orbit EdTech"]
cities = ["Chennai", "Bangalore", "Hyderabad", "Pune", "Remote"]
levels = ["fresher", "junior", "mid"]
jobs = []
n = 0
level_words = {"fresher": ("Graduate", "0-1 years"), "junior": ("Junior", "1-3 years"), "mid": ("", "3-5 years")}
for r in roles:
    ranked = sorted(r["required_skills"].items(), key=lambda kv: -kv[1])
    for j in range(4):
        n += 1
        lvl = levels[j % 3] if j < 3 else random.choice(levels)
        city = cities[(n + j) % len(cities)]
        comp = companies[(n * 7 + j) % len(companies)]
        k = random.randint(5, min(8, len(ranked)))
        top = [s for s, _ in ranked[:3]]
        rest = random.sample([s for s, _ in ranked[3:]], k - 3)
        sk = top + rest
        nice = random.sample([s for s in slugs if name_of[s] not in [name_of[x] for x in sk] and s in r["resources"]] or list(slugs), 0)
        prefix, yrs = level_words[lvl]
        title = (prefix + " " + r["title"]).strip()
        names = [name_of[s] for s in sk]
        desc = (f"[SAMPLE DATA - synthetic listing for demo purposes] {comp} is hiring a {title} ({yrs}) "
                f"in {city}. {r['description']} You will work with {', '.join(names[:-1])} and {names[-1]}. "
                f"Must-have: {', '.join(names[:3])}. Nice to have: {', '.join(names[3:])}. "
                f"We value clear communication, ownership and a willingness to learn.")
        jobs.append({"external_id": f"sample-{n:03d}", "title": title, "company": f"{comp} (Sample)",
                     "location": city, "experience_level": lvl, "description": desc, "skills": sk,
                     "url": None, "is_sample": True, "role_slug": r["slug"]})
print("jobs", len(jobs))
assert len(jobs) >= 50
assert {j["location"] for j in jobs} == set(cities)

(OUT / "skills.json").write_text(json.dumps({"_meta": {"version": 1, "count": len(skills)}, "skills": skills}, indent=1) + "\n")
(OUT / "roles.json").write_text(json.dumps({"_meta": {"version": 1, "weights": "normalized to sum 100"}, "roles": roles}, indent=1) + "\n")
(OUT / "sample_jobs.json").write_text(json.dumps({"_meta": {"notice": "SAMPLE DATA: all companies and listings are fictional and generated for demo/testing.", "count": len(jobs)}, "jobs": jobs}, indent=1) + "\n")
