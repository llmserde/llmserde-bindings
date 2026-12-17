"""
Tests for the llmserde Python bindings.

Run after building the extension with `maturin develop`:
    cd llmserde-bindings/python
    maturin develop
    pytest tests/
"""

import json
import pytest
import llmserde


# ---------------------------------------------------------------------------
# sanitize()
# ---------------------------------------------------------------------------


class TestSanitize:
    def test_basic_object(self):
        raw = '{"key": "value"}'
        result = llmserde.sanitize(raw)
        assert json.loads(result) == {"key": "value"}

    def test_trailing_comma_and_comment(self):
        raw = '''Here is your config:
```json
{
  "server": "localhost",
  "port": 8080,
  "features": ["logging", "auth",], // trailing comma
}
```
Enjoy!'''
        result = llmserde.sanitize(raw)
        data = json.loads(result)
        assert data["server"] == "localhost"
        assert data["port"] == 8080
        assert data["features"] == ["logging", "auth"]

    def test_conversational_preamble(self):
        raw = 'Sure! Here is the JSON: {"key": "value"}'
        result = llmserde.sanitize(raw)
        assert json.loads(result) == {"key": "value"}

    def test_markdown_fence_extraction(self):
        raw = "```json\n{\"x\": 1}\n```"
        result = llmserde.sanitize(raw)
        assert json.loads(result) == {"x": 1}

    def test_no_json_raises(self):
        with pytest.raises(llmserde.LlmSerdeError):
            llmserde.sanitize("There is no JSON here at all.")

    def test_returns_string(self):
        result = llmserde.sanitize('{"a": 1}')
        assert isinstance(result, str)


# ---------------------------------------------------------------------------
# parse()
# ---------------------------------------------------------------------------


class TestParse:
    @pytest.mark.parametrize("raw", ["9007199254740991", "-9007199254740991"])
    def test_value_only_safe_integer_is_exact(self, raw):
        value = llmserde.parse(raw)
        assert type(value) is int
        assert value == int(raw)

    @pytest.mark.parametrize(
        "raw", ["9007199254740992", "-9007199254740992", '{"n":9007199254740992}']
    )
    def test_value_only_rejects_unsafe_integer_before_conversion(self, raw):
        with pytest.raises(llmserde.LlmSerdeError, match="unsafe_integer"):
            llmserde.parse(raw)

    def test_basic_dict(self):
        raw = '{"name": "Alice", "age": 30}'
        data = llmserde.parse(raw)
        assert data == {"name": "Alice", "age": 30}

    def test_returns_dict(self):
        result = llmserde.parse('{"k": "v"}')
        assert isinstance(result, dict)

    def test_returns_list(self):
        result = llmserde.parse("[1, 2, 3]")
        assert result == [1, 2, 3]
        assert isinstance(result, list)

    def test_nested_types(self):
        raw = '{"flag": true, "score": 3.14, "nada": null, "tags": ["a", "b"]}'
        data = llmserde.parse(raw)
        assert data["flag"] is True
        assert abs(data["score"] - 3.14) < 1e-9
        assert data["nada"] is None
        assert data["tags"] == ["a", "b"]

    def test_with_markdown_fence(self):
        raw = "```json\n{\"x\": 99}\n```"
        data = llmserde.parse(raw)
        assert data == {"x": 99}

    def test_repair_truncation_true(self):
        truncated = '{"key": "value", "list": [1, 2, 3'
        data = llmserde.parse(truncated, repair_truncation=True)
        assert data["key"] == "value"
        assert data["list"][:3] == [1, 2, 3]

    def test_repair_truncation_default_false(self):
        truncated = '{"name": "Bob", "val": '
        with pytest.raises(llmserde.LlmSerdeError):
            llmserde.parse(truncated)

    def test_no_json_raises(self):
        with pytest.raises(llmserde.LlmSerdeError):
            llmserde.parse("nothing here")


# ---------------------------------------------------------------------------
# LlmSerdeError
# ---------------------------------------------------------------------------


class TestException:
    def test_is_value_error(self):
        """LlmSerdeError must be a subclass of ValueError for easy except clauses."""
        with pytest.raises(ValueError):
            llmserde.sanitize("no json")


# ---------------------------------------------------------------------------
# find_incomplete_reason()
# ---------------------------------------------------------------------------


class TestFindIncompleteReason:
    def test_complete_input_returns_none(self):
        assert llmserde.find_incomplete_reason('{"a": 1}') is None

    def test_unclosed_string(self):
        assert llmserde.find_incomplete_reason('{"a": "hello') == "unclosed_string"

    def test_unclosed_delimiters(self):
        assert (
            llmserde.find_incomplete_reason('{"a": [1, 2, 3]')
            == "unclosed_delimiters"
        )

    def test_empty_input_returns_none(self):
        assert llmserde.find_incomplete_reason("") is None

    def test_never_repairs(self):
        """It only classifies; it must not return anything but the two reasons or None."""
        result = llmserde.find_incomplete_reason('{"a": "hello')
        assert result in ("unclosed_string", "unclosed_delimiters", None)


# ---------------------------------------------------------------------------
# sanitize() with repair_truncation
# ---------------------------------------------------------------------------


class TestSanitizeRepairTruncation:
    def test_sanitize_repair_truncated_object(self):
        truncated = '{"name": "Alice", "scores": [1, 2, 3'
        result = llmserde.sanitize(truncated, repair_truncation=True)
        data = json.loads(result)
        assert data["name"] == "Alice"

    def test_sanitize_repair_false_fails_on_truncated(self):
        truncated = '{"name": "Bob", "val": '
        with pytest.raises(llmserde.LlmSerdeError):
            llmserde.sanitize(truncated, repair_truncation=False)

    def test_sanitize_repair_default_false(self):
        """repair_truncation defaults to False."""
        truncated = '{"name": "Carol", "val": '
        with pytest.raises(llmserde.LlmSerdeError):
            llmserde.sanitize(truncated)

    def test_sanitize_repair_returns_string(self):
        truncated = '{"x": 1, "y": [1, 2'
        result = llmserde.sanitize(truncated, repair_truncation=True)
        assert isinstance(result, str)
        data = json.loads(result)
        assert data["x"] == 1


# ---------------------------------------------------------------------------
# validate()
# ---------------------------------------------------------------------------


class TestValidate:
    PERSON_SCHEMA = {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "age": {"type": "integer"},
        },
        "required": ["name", "age"],
    }

    def test_valid_data_returns_dict(self):
        raw = '{"name": "Alice", "age": 30}'
        result = llmserde.validate(raw, self.PERSON_SCHEMA)
        assert result == {"name": "Alice", "age": 30}

    def test_valid_with_markdown_fence(self):
        raw = '```json\n{"name": "Bob", "age": 25}\n```'
        result = llmserde.validate(raw, self.PERSON_SCHEMA)
        assert result["name"] == "Bob"

    def test_schema_mismatch_raises(self):
        raw = '{"name": 42, "age": 30}'  # name should be string
        with pytest.raises(llmserde.LlmSerdeError):
            llmserde.validate(raw, self.PERSON_SCHEMA)

    def test_missing_required_field_raises(self):
        raw = '{"name": "Alice"}'  # age required
        with pytest.raises(llmserde.LlmSerdeError):
            llmserde.validate(raw, self.PERSON_SCHEMA)

    def test_no_json_raises(self):
        with pytest.raises(llmserde.LlmSerdeError):
            llmserde.validate("no json at all", self.PERSON_SCHEMA)

    def test_repair_truncation_then_validate(self):
        truncated = '{"name": "Alice", "age": 30'
        result = llmserde.validate(truncated, self.PERSON_SCHEMA, repair_truncation=True)
        assert result["name"] == "Alice"
        assert result["age"] == 30

    def test_error_is_value_error(self):
        raw = '{"name": 42, "age": 30}'
        with pytest.raises(ValueError):
            llmserde.validate(raw, self.PERSON_SCHEMA)

    def test_has_message(self):
        with pytest.raises(llmserde.LlmSerdeError, match=r".+"):
            llmserde.sanitize("no json")
