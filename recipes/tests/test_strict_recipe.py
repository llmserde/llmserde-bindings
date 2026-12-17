"""Run with an installed llmserde wheel and recipes/requirements.txt; no model call."""

import copy
import sys
from pathlib import Path
from typing import Literal

import llmserde
import pytest
from pydantic import BaseModel, ConfigDict, ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import strict_recipe  # noqa: E402

ITEM = '{"id":"R1","severity":"high","line":3}'


def body(**overrides):
    fields = {"complete": "true", "items": "[]"}
    fields.update(overrides)
    return "{" + ",".join(f'"{k}":{v}' for k, v in fields.items()) + "}"


def decision(raw):
    application = strict_recipe.admit(raw)["application"]
    return application["decision"], application["reasons"]


def test_strict_typed_value_is_accepted():
    result = strict_recipe.admit(body(items=f"[{ITEM}]"))
    assert result["application"] == {"decision": "accepted", "reasons": []}
    assert result["upstream"]["report"]["checks"]["application_type"] == "passed"
    assert result["upstream"]["report"]["checks"]["schema"] == "not_run"


@pytest.mark.parametrize(
    "raw",
    [
        '{"complete":false,"complete":true,"items":[]}',
        '{"complete":true,"complete":false,"items":[]}',
        '{"complete":false,"\\u0063omplete":true,"items":[]}',
        f'{{"complete":true,"items":[{ITEM}],"items":[]}}',
        '{"complete":true,"items":[{"id":"R1","severity":"high","severity":"low","line":3}]}',
    ],
)
def test_duplicate_members_are_refused_before_decoding(raw):
    result = strict_recipe.admit(raw)
    assert result["application"]["decision"] == "rejected"
    assert result["upstream"]["error"]["code"] == "duplicate_key"
    assert result["upstream"]["report"]["checks"]["application_type"] == "not_run"


@pytest.mark.parametrize("complete", ["1", "1.0", '"true"', '"false"'])
def test_boolean_must_be_a_json_boolean(complete):
    result = strict_recipe.admit(body(complete=complete))
    assert result["upstream"]["error"]["code"] == "application_type_rejected"
    assert result["upstream"]["error"]["upstream_disposition"] == "accepted"


def test_false_is_type_valid_but_not_admitted():
    assert decision(body(complete="false")) == ("rejected", ["incomplete"])


def test_pydantic_strict_literal_true_accepts_numbers_in_pinned_version():
    # Why Result uses StrictBool. Observed with pydantic==2.13.5; recheck on upgrade.
    class LiteralTrue(BaseModel):
        model_config = ConfigDict(strict=True)
        complete: Literal[True]

    assert LiteralTrue.model_validate({"complete": 1}, strict=True).complete == 1
    with pytest.raises(ValidationError):
        LiteralTrue.model_validate({"complete": "true"}, strict=True)


@pytest.mark.parametrize(
    "raw",
    [
        '{"complete":true}',
        body(extra="1"),
        body(items='[{"id":"R1","severity":"high","line":"3"}]'),
        body(items='[{"id":"R1","severity":"high","line":true}]'),
        body(items='[{"id":"R1","severity":"high","line":3.0}]'),
        body(items='[{"id":"R1","severity":"high","line":3,"location":7}]'),
        body(items="[" + ",".join([ITEM] * 21) + "]"),
    ],
)
def test_application_type_rejections_are_structured(raw):
    result = strict_recipe.admit(raw)
    assert result["application"]["decision"] == "rejected"
    assert result["upstream"]["error"]["code"] == "application_type_rejected"


@pytest.mark.parametrize(
    "raw, reason",
    [
        ("```json\n" + body() + "\n```", "surrounding_text"),
        ("Result: " + body(), "surrounding_text"),
        (body()[:-1] + ",}", "non_strict_syntax"),
        (" " + body(), "surrounding_text"),
    ],
)
def test_strict_policy_does_not_inherit_the_normalized_default(raw, reason):
    result = strict_recipe.admit(raw)
    assert result["upstream"]["status"] == "accepted"
    assert result["application"]["decision"] == "rejected"
    assert reason in result["application"]["reasons"]


def test_surrounding_json_whitespace_is_strict_json():
    assert decision(" \n" + body() + "\r\n\t") == ("accepted", [])


@pytest.mark.parametrize(
    "raw, reason",
    [
        ("", "no_valid_output"),
        ("  \n", "no_valid_output"),
        (body()[:-1], "upstream:extraction_failed"),
        (body() + " " + body(), "upstream:ambiguous_candidates"),
    ],
)
def test_no_valid_output_is_not_an_empty_result(raw, reason):
    assert decision(raw) == ("rejected", [reason])
    assert decision(body(items="[]")) == ("accepted", [])


def test_native_envelope_is_preserved_unchanged():
    raw = "Result: " + body()
    direct = llmserde.parse_with_report(raw, decoder=strict_recipe.decode)
    result = strict_recipe.admit(raw)
    assert result["upstream"] == direct
    snapshot = copy.deepcopy(result["upstream"])
    assert result["application"]["decision"] == "rejected"
    assert result["upstream"] == snapshot


def test_private_draft_reports_do_not_satisfy_the_launch_profile():
    raw = body()
    report = llmserde.parse_with_report(raw)["report"]
    assert report["contract_version"] == "acceptance-report/0.1"
    report["contract_version"] = "acceptance-report/0.2"
    assert strict_recipe.strictness_violations(raw, report) == ["unknown_report_contract"]
    report["contract_version"] = "acceptance-report/0.1"
    report["policy"]["profile"] = "legacy"
    assert strict_recipe.strictness_violations(raw, report) == ["unsupported_parser_profile"]
