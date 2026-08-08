"""G-2a/2b/2c/G-5a: entity matcher, dynamic K, dedup, version resolution."""
from app.models import Entities, ToolCandidate
from app.router.selection.dedup import DedupEngine
from app.router.selection.dynamic_k import DynamicKSelector
from app.router.selection.entity_matcher import extract
from app.router.selection.version_resolver import VersionResolver, has_legacy_signal


def test_email_extraction():
    assert extract("email jordan@corp.com the report").emails == ["jordan@corp.com"]


def test_user_and_member_ids():
    assert extract("SSN for user U-1002").user_ids == ["U-1002"]
    assert extract("membership for member M-55").member_ids == ["M-55"]


def test_dynamic_k_single():
    assert DynamicKSelector().select_k([0.95, 0.42, 0.38]) == 1


def test_dynamic_k_multi():
    assert DynamicKSelector().select_k([0.92, 0.89, 0.87, 0.41]) == 3


def test_dynamic_k_destructive_gating():
    sel = DynamicKSelector(destructive_threshold=0.85)
    assert sel.select_k([0.78], tools=[{"side_effects": "destructive"}]) == 0
    assert sel.select_k([0.9], tools=[{"side_effects": "destructive"}]) == 1


def test_dedup_collapses_group(catalog):
    dedup = DedupEngine(catalog)
    cands = [
        ToolCandidate("user.get_user", 0.88),
        ToolCandidate("user.fetch_profile", 0.86),
        ToolCandidate("user.lookup_member", 0.84),
    ]
    out = dedup.deduplicate(cands, Entities())
    assert len(out) == 1


def test_dedup_email_bonus_picks_by_email(catalog):
    dedup = DedupEngine(catalog)
    cands = [
        ToolCandidate("user.get_user", 0.88),
        ToolCandidate("user.get_user_by_email", 0.80),
    ]
    out = dedup.deduplicate(cands, Entities(emails=["a@b.com"]))
    assert out[0].tool_id == "user.get_user_by_email"


def test_version_default_current(catalog):
    vr = VersionResolver(catalog)
    cands = [ToolCandidate("fin.create_invoice", 0.9), ToolCandidate("fin.create_invoice_v2", 0.9)]
    out = [c.tool_id for c in vr.resolve(cands, "create an invoice for CUST-1")]
    assert "fin.create_invoice_v2" in out and "fin.create_invoice" not in out


def test_version_explicit_legacy(catalog):
    assert has_legacy_signal("use the legacy v1 format")
    vr = VersionResolver(catalog)
    cands = [ToolCandidate("fin.create_invoice", 0.9), ToolCandidate("fin.create_invoice_v2", 0.9)]
    out = [c.tool_id for c in vr.resolve(cands, "create a legacy v1 invoice")]
    assert "fin.create_invoice" in out and "fin.create_invoice_v2" not in out
