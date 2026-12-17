"""Type stubs for the llmserde native extension.

`parse` returns whatever JSON value the model emitted, so it is typed as
`Any` rather than `dict`: JSON documents may legitimately have a list or a
scalar at the root.
"""

from typing import Any, Callable, Generic, Literal, TypedDict, TypeVar, Union, overload

__all__ = [
    "sanitize",
    "parse",
    "parse_with_report",
    "validate",
    "find_incomplete_reason",
    "LlmSerdeError",
    "Accepted",
    "Rejected",
]

_T = TypeVar("_T")

class LlmSerdeError(ValueError):
    """Raised when input cannot be extracted, parsed, or validated."""

def sanitize(raw: str, repair_truncation: bool = False, *, capture_error_input: bool = True) -> str:
    """Extract and repair JSON from raw LLM output, returning a JSON string.

    Set ``repair_truncation`` to allow approximations: truncated structures are
    closed. Nested salvage is a separate option on parse_with_report.
    """
    ...

def parse(raw: str, repair_truncation: bool = False, *, capture_error_input: bool = True) -> Any:
    """Extract, sanitize and parse raw LLM output into a native Python value."""
    ...

def validate(
    raw: str, schema: dict[str, Any], repair_truncation: bool = False, *, capture_error_input: bool = True
) -> Any:
    """Sanitize raw output and validate it against a JSON Schema.

    ``schema`` is a Python ``dict``, matching the PyO3 boundary. It was typed
    as ``str`` here, so a type checker rejected the only call that works and
    approved one that raises ``TypeError`` at runtime.
    """
    ...

def find_incomplete_reason(raw: str) -> str | None:
    """Report why ``raw`` looks like incomplete JSON, without repairing it.

    Evidence for display or flow control only, e.g. deciding whether to keep
    waiting on a stream. Never a repair and never acceptance: ``None`` does
    not mean ``raw`` is valid JSON.

    Returns ``"unclosed_string"``, ``"unclosed_delimiters"``, or ``None``.
    """
    ...

# Partial acceptance report; runtime decoder effects and preservation are unknown.
class Accepted(TypedDict, Generic[_T]):
    status: Literal["accepted"]
    value: _T
    report: dict[str, Any]

class Rejected(TypedDict):
    status: Literal["rejected"]
    error: dict[str, Any]
    report: dict[str, Any]

@overload
def parse_with_report(raw: str, *, repair_truncation: bool = False, salvage_nested: bool = False, capture_error_input: bool = True, candidate_selection: Literal["reject_ambiguous", "first", "last"] = "reject_ambiguous", decoder: Callable[[Any], _T]) -> Union[Accepted[_T], Rejected]: ...
@overload
def parse_with_report(raw: str, *, repair_truncation: bool = False, salvage_nested: bool = False, capture_error_input: bool = True, candidate_selection: Literal["reject_ambiguous", "first", "last"] = "reject_ambiguous", decoder: None = None) -> Union[Accepted[object], Rejected]: ...
