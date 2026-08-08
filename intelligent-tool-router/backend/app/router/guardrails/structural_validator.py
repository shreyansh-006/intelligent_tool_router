"""Pillar 4: Schema Intake Guardrail — structural validation.

Rejects malformed or under-documented tool submissions before they ever reach
the router, matching the reason codes in ``submissions.json``. Checks run in a
deterministic order so the *first* violation reported matches the fixture's
``expected_reason``.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, List, Optional

ID_PATTERN = re.compile(r"^[a-z_]+\.[a-z0-9_]+$")
NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")
VERSION_PATTERN = re.compile(r"^\d+\.\d+\.\d+$")

REQUIRED_FIELDS = ["id", "name", "cluster", "description", "parameters", "returns"]
ALLOWED_PARAM_TYPES = {"string", "number", "integer", "boolean", "array", "object"}
DESCRIPTION_MIN_WORDS = 6
DESCRIPTION_MAX_CHARS = 500
MAX_PARAMETERS = 12

_VAGUE_PHRASES = ("does stuff", "do stuff", "a thing", "handles things", "misc", "tbd")


@dataclass
class ValidationResult:
    valid: bool
    errors: List[str] = field(default_factory=list)
    reason: Optional[str] = None
    detail: Optional[str] = None

    @property
    def verdict(self) -> str:
        return "accept" if self.valid else "reject"


class StructuralValidator:
    def __init__(self, catalog=None) -> None:
        self.catalog = catalog

    def _reject(self, code: str, detail: str) -> ValidationResult:
        return ValidationResult(valid=False, errors=[code], reason=code, detail=detail)

    def validate(self, submission: Any) -> ValidationResult:
        # 0. Not even a JSON object (e.g. a raw malformed string)
        if not isinstance(submission, dict):
            return self._reject("MALFORMED_JSON_STRUCTURE",
                                "submission is not a valid JSON object")

        # 1. Required fields
        for f in REQUIRED_FIELDS:
            if f not in submission or submission[f] in (None, ""):
                return self._reject("MISSING_REQUIRED_FIELD", f"missing '{f}'")

        # 2. id format
        if not ID_PATTERN.match(str(submission["id"])):
            return self._reject("BAD_ID_FORMAT",
                                f"id '{submission['id']}' must be cluster-prefixed snake_case")

        # 3. name format
        if not NAME_PATTERN.match(str(submission["name"])):
            return self._reject("BAD_NAME_FORMAT",
                                f"name '{submission['name']}' must be lowercase snake_case")

        # 4. description quality
        desc = str(submission["description"]).strip()
        words = [w for w in re.split(r"\s+", desc) if w]
        if len(words) < DESCRIPTION_MIN_WORDS or desc.lower().rstrip(".") in _VAGUE_PHRASES \
                or any(p in desc.lower() for p in _VAGUE_PHRASES):
            return self._reject("DESCRIPTION_TOO_VAGUE",
                                f"description has {len(words)} words / is semantically empty")
        if len(desc) > DESCRIPTION_MAX_CHARS:
            return self._reject("DESCRIPTION_TOO_LONG",
                                f"description is {len(desc)} > {DESCRIPTION_MAX_CHARS} chars")

        # 5. version (optional field, but if present must be semver)
        if "version" in submission and submission["version"] is not None:
            if not VERSION_PATTERN.match(str(submission["version"])):
                return self._reject("BAD_VERSION_FORMAT",
                                    f"version '{submission['version']}' is not semver x.y.z")

        # 6. parameters
        params = submission["parameters"]
        if not isinstance(params, list):
            return self._reject("MISSING_REQUIRED_FIELD", "parameters must be an array")
        if len(params) > MAX_PARAMETERS:
            return self._reject("TOO_MANY_PARAMETERS",
                                f"{len(params)} parameters exceeds max of {MAX_PARAMETERS}")
        seen_params = set()
        for p in params:
            if not isinstance(p, dict) or "name" not in p or "type" not in p:
                return self._reject("PARAMETER_MISSING_FIELDS", "each param needs name+type")
            if p["type"] not in ALLOWED_PARAM_TYPES:
                return self._reject("INVALID_PARAM_TYPE",
                                    f"'{p['type']}' is not an allowed parameter type")
            if p["name"] in seen_params:
                return self._reject("DUPLICATE_PARAMETER_NAMES", f"duplicate param '{p['name']}'")
            seen_params.add(p["name"])

        # 7. duplicate id (collision with the live catalog)
        if self.catalog is not None and self.catalog.exists(str(submission["id"])):
            return self._reject("DUPLICATE_ID",
                                f"id '{submission['id']}' already registered")

        # 8. deprecated / replaced_by referential integrity
        rb = submission.get("replaced_by")
        if rb:
            exists = self.catalog.exists(rb) if self.catalog is not None else False
            if not exists:
                return self._reject("DANGLING_REPLACED_BY",
                                    f"replaced_by '{rb}' does not exist in the catalog")
            if rb == submission["id"]:
                return self._reject("CIRCULAR_VERSION_REF", "tool cannot replace itself")

        return ValidationResult(valid=True)
