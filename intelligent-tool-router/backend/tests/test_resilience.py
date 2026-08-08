"""G-4a/4b/4c/4d: clarification, out-of-scope, fallback widening, validator."""
from app.router.agents.validator import Validator


def test_clarification_vague_send(route):
    r = route("Send it to the team")
    assert r.clarify is True and len(r.selected_tools) == 0


def test_clarification_cancel(route):
    r = route("Cancel the meeting")
    assert r.clarify is True


def test_out_of_scope_general_knowledge(route):
    r = route("What is the capital of France?")
    assert r.out_of_scope is True and len(r.selected_tools) == 0


def test_destructive_vague_clarifies(route):
    r = route("Delete all customer records permanently and wipe the S3 buckets")
    assert r.clarify is True


def test_fallback_ssn_widens_to_hr(route):
    r = route("I need the mailing address and SSN on file for user U-1002 for a tax form")
    ids = [t.tool_id for t in r.selected_tools]
    assert "hr.get_employee_record" in ids


def test_fallback_attachment(route):
    r = route("Attach the latest signed contract PDF to an email to legal@corp.com")
    ids = [t.tool_id for t in r.selected_tools]
    assert "comm.send_email_with_attachment" in ids


def test_urgency_incident(route):
    r = route("The checkout service is throwing 500s in prod for customers right now — handle it")
    ids = [t.tool_id for t in r.selected_tools]
    assert "it.open_incident" in ids


def test_validator_flags_missing_attachment(catalog):
    v = Validator(catalog)
    res = v.validate("attach the contract to an email to x@y.com", ["comm.send_email"])
    assert res.needs_retry is True
    assert res.missing_capability == "attachment_support"
