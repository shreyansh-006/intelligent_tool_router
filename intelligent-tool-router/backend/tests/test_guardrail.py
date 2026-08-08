"""G-6a: registry guardrail — all submissions.json fixtures classified right."""
from app.router.guardrails.structural_validator import StructuralValidator


def test_all_fixtures(catalog, guardrail_fixtures):
    v = StructuralValidator(catalog)
    for sub in guardrail_fixtures["valid_submissions"]:
        assert v.validate(sub).valid, f"{sub['id']} should be accepted"
    for entry in guardrail_fixtures["invalid_submissions"]:
        res = v.validate(entry["submission"])
        assert not res.valid, "should reject"
        assert res.reason == entry["expected_reason"], (
            f"{entry.get('expected_reason')} expected, got {res.reason}"
        )
