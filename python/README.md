# LLMSerde for Python

LLMSerde parses untrusted LLM output into typed objects with an audit report.

Pass your SDK’s original reply text to the local parser. You get a value
or a rejection, plus a report showing which checks ran. Supply a decoder
to check the type your application expects. [Try a reply in the browser](https://llmserde.org/#try).

Use Python 3.10 or later in a virtual environment.
[PyPI](https://pypi.org/project/llmserde/0.1.0/) · [Python quickstart](https://llmserde.org/getting-started.html#python-compose-a-runtime-decoder)

```sh
python -m pip install llmserde==0.1.0
```

```python
import llmserde

def count(value):
    if not isinstance(value, dict) or type(value.get('count')) is not int:
        raise ValueError('expected integer count')
    return value['count']

result = llmserde.parse_with_report('prefix {"count":2,}', decoder=count)
assert result['status'] == 'accepted' and result['value'] == 2
print(result['report']['checks'])
```

Change the input to `{"count":"two"}` to see `application_type_rejected`.
The parser accepted the JSON and the decoder rejected the string.
Inspect `result["report"]["checks"]["application_type"]` for the decoder
outcome and `result["error"]["upstream_disposition"]` for the parser’s decision.

## Runtime decoders

The [Pydantic recipe](https://github.com/llmserde/llmserde-bindings/blob/main/recipes/pydantic_recipe.py)
shows how to reuse a validator. To turn the homepage example into a regression
test, see [the document tagger](https://github.com/llmserde/llmserde-bindings/blob/main/recipes/tests/test_tags.py).

A synchronous decoder may return a custom object. If it returns a generator,
the callback can pass without running the generator body. Validate before
returning lazy values. Awaitables and async generators are refused. Interrupts
propagate. Caller code owns schema checks, business rules and permission to act.

## Options and values

`parse_with_report` accepts independent `repair_truncation` and `salvage_nested`
options, plus `candidate_selection` (`reject_ambiguous`, `first`, `last`).
Recovery is off by default. Selection happens before decoding. Python `None`
represents JSON null. Missing fields remain absent.

The report profile rejects duplicate keys and integers beyond JavaScript's safe
integer range for portability. The value-only `parse` API enforces the same
numeric limit and discards acceptance evidence. `sanitize` returns JSON text.
Both have an independent `repair_truncation=False` argument and do not enable
nested salvage. Python objects are allocated during conversion; this is not a
zero-copy interface.

Report spans (`selection.input_span`, `error.input_span`, operation spans) are
zero-based, half-open **UTF-8 byte** offsets into the original input, not
`str` indices. Slice `raw.encode('utf-8')[start:end]` to recover the text; the
two differ as soon as the input contains non-ASCII characters.

`find_incomplete_reason(raw)` returns `"unclosed_string"`, `"unclosed_delimiters"`,
or `None`. It never repairs anything and is evidence for display or flow control
(e.g. deciding whether to keep waiting on a stream), not an acceptance signal.

`validate(raw, schema_dict)` returns a native value after local schema validation
or raises `LlmSerdeError`. Its schema root is a Python dictionary. This separate
API does not add a schema check to `parse_with_report` and does not establish
application rules or model completion. Consult the shipped
[type declarations](https://github.com/llmserde/llmserde-bindings/blob/main/python/llmserde.pyi) for signatures.

For local builds and tests see the [contributor guide](https://github.com/llmserde/llmserde-bindings/blob/main/CONTRIBUTING.md#python).

## Confidential diagnostics

For confidential input, pass `capture_error_input=False` to `parse`,
`sanitize`, `validate` or `parse_with_report`. This omits core parser
snapshots and value-bearing validation diagnostics. The default keeps the
existing diagnostics. Successful results contain the application value.
User-supplied decoders control their own logging.
