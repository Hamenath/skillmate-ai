import pytest

from app.ai.embeddings import HashEmbeddingService, cosine
from app.ai.skill_normalizer import SkillNormalizer, get_normalizer, get_taxonomy


@pytest.mark.parametrize(
    ("raw", "slug"),
    [
        ("ReactJS", "react"),
        ("react.js", "react"),
        ("  Node JS ", "node-js"),
        ("sklearn", "scikit-learn"),
        ("Postgres", "postgresql"),
        ("k8s", "kubernetes"),
        ("C++", "cpp"),
        ("C#", "csharp"),
        ("GCP", "google-cloud"),
        ("Machine-Learning", "machine-learning"),
        ("REST API", "rest-apis"),
        ("CI/CD", "ci-cd"),
    ],
)
def test_alias_lookup(raw: str, slug: str) -> None:
    n = get_normalizer().normalize(raw)
    assert n.slug == slug and n.method == "alias" and n.score == 1.0


def test_embedding_fallback_above_threshold() -> None:
    n = get_normalizer().normalize("tensorflow2")
    assert n.slug == "tensorflow" and n.method == "embedding" and n.score >= 0.82


def test_unknown_skill_flagged() -> None:
    n = get_normalizer().normalize("Basket weaving")
    assert n.slug is None and n.method == "unknown" and n.name == "Basket weaving"


def test_empty_input() -> None:
    assert get_normalizer().normalize("  ;  ").method == "unknown"


def test_normalize_many_dedupes() -> None:
    out = get_normalizer().normalize_many(["React", "reactjs", "React.js", "Rust", "rust"])
    assert [n.slug for n in out] == ["react", "rust"]


def test_threshold_is_respected() -> None:
    strict = SkillNormalizer(get_taxonomy(), HashEmbeddingService(), threshold=0.999)
    assert strict.normalize("tensorflow2").slug is None


def test_find_in_text_handles_ambiguous_tokens() -> None:
    tax = get_taxonomy()
    found = tax.find_in_text("We go to market with C and R. TF-IDF features. Power BI dashboards. Go services.")
    assert "c" in found and "r" in found and "power-bi" in found and "go" in found
    assert "tensorflow" not in found and "business-intelligence" not in found
    assert tax.find_in_text("let's go to the park") == []


def test_taxonomy_size_and_categories() -> None:
    tax = get_taxonomy()
    assert len(tax.skills) >= 300
    assert {"languages", "ml", "data", "web", "cloud", "devops", "databases", "soft-skills"} <= {
        s.category for s in tax.skills.values()
    }
    assert tax.name("nope") == "nope" and tax.category("nope") == "custom"


def test_hash_embeddings_are_deterministic_and_normalised() -> None:
    svc = HashEmbeddingService()
    a, b = svc.embed(["python developer", "python developer"])
    assert a == b and len(a) == 384
    assert cosine(a, b) == pytest.approx(1.0)
    assert cosine(*svc.embed(["react js", "reactjs"])) > cosine(*svc.embed(["react js", "accounting"]))
    assert cosine([0.0] * 3, [0.0] * 3) == 0.0
