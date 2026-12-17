"""Strict whole-input admission over the installed llmserde wheel.

Run against an installed llmserde wheel and pydantic==2.13.5; no model call.

llmserde's default profile is normalized: it extracts a candidate from prose or
fences and normalizes syntax, and reports both. Swapping ``json.loads`` for
llmserde therefore widens what an application accepts unless it reads that
evidence. This recipe keeps the native envelope unchanged and adds a separate
application decision that admits only what a whole-input strict JSON parser
would accept, decoded into exact application types.
"""

import json
from typing import Literal

import llmserde
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr

KNOWN_CONTRACTS = {"acceptance-report/0.1"}
JSON_WHITESPACE = b" \t\r\n"


class Item(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    id: StrictStr
    severity: Literal["high", "low"]
    line: StrictInt = Field(ge=1)


class Result(BaseModel):
    # StrictBool, not Literal[True]: with Pydantic 2.13.5 a strict
    # Literal[True] field accepts JSON 1 and 1.0. Requiring `true` is an
    # application rule checked after type validation.
    model_config = ConfigDict(strict=True, extra="forbid")
    complete: StrictBool
    items: list[Item] = Field(max_length=20)


def decode(value):
    return Result.model_validate(value, strict=True).model_dump(mode="json")


def strictness_violations(raw, report):
    if report.get("contract_version") not in KNOWN_CONTRACTS:
        return ["unknown_report_contract"]
    if report.get("policy", {}).get("profile") != "normalized":
        return ["unsupported_parser_profile"]
    reasons = []
    if report["disposition"] != "accepted":
        reasons.append("recovered_value")
    if report["checks"]["original_syntax"] != "passed":
        reasons.append("non_strict_syntax")
    # Spans are UTF-8 byte offsets into the original input, not str indices.
    start, end = report["selection"]["input_span"]
    encoded = raw.encode("utf-8")
    if (encoded[:start] + encoded[end:]).strip(JSON_WHITESPACE):
        reasons.append("surrounding_text")
    # `outcome.was_extracted` records fence origin only; operations and the span
    # are the evidence for any extraction. Selecting a candidate surrounded only
    # by JSON whitespace is the JSON grammar, not a relaxation.
    for operation in report["transformations"]["operations"]:
        if operation["code"] != "extract_candidate":
            reasons.append("transformation:" + operation["code"])
    return reasons


def admit(raw):
    """Return the unchanged native envelope plus a separate application decision."""
    upstream = llmserde.parse_with_report(raw, decoder=decode)
    if upstream["status"] == "rejected":
        code = upstream["error"]["code"]
        reasons = ["no_valid_output" if code == "no_json_found" else "upstream:" + code]
    else:
        reasons = strictness_violations(raw, upstream["report"])
        if upstream["value"]["complete"] is not True:
            reasons.append("incomplete")
    decision = "rejected" if reasons else "accepted"
    return {"upstream": upstream, "application": {"decision": decision, "reasons": reasons}}


if __name__ == "__main__":
    print(json.dumps(admit('{"complete":true,"items":[]}'), ensure_ascii=False))
