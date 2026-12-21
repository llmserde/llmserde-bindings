# LLMSerde for Python

LLMSerde parses untrusted LLM output into typed objects with an audit report.

Use your existing model SDK and pass its output to the local parser. The
decoder checks the application type. The `acceptance-report/0.1` report
records which checks ran. These bindings do not send HTTP requests to providers.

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

The example accepts an integer and rejects a string. Try
`llmserde.parse_with_report('{"count":"two"}', decoder=count)` and inspect
the returned `status`.

`parse_with_report` accepts independent `repair_truncation` and `salvage_nested`
options, plus `candidate_selection` (`reject_ambiguous`, `first`, `last`).
Recovery is off by default. Selection happens before decoding. A rejected
application decoder retains the parser's previous disposition in
`error.upstream_disposition`; its internal effects remain unknown. Async
results are refused. Interrupts are not swallowed. Python `None` represents JSON
null; absent object fields remain absent.

The reference flow for a typed model-output boundary is the Rust MCP host
recipe in `llmserde-client`
([`recipes/mcp-host`](https://github.com/llmserde/llmserde-client/tree/main/recipes/mcp-host)):
it parses a model's proposed tool arguments, validates the accepted value
against the original schema, and only then builds a typed Rust value. This
package composes parsing with a caller-supplied runtime decoder — Pydantic, or
the `count` callback above — and records its outcome as
`checks.application_type` inside the returned report. Original-schema
validation and the application's final acceptance/dispatch decision remain
separate. The Python package does not implement MCP.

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

Build with `maturin build --release --locked`; install the resulting wheel into a
fresh virtual environment. The abi3 wheel targets Python 3.10 and later. The
release evidence must identify which operating systems, architectures and Python
versions were actually installed and executed; a compiled wheel alone does not
prove its target can run it.

A synchronous decoder may return an arbitrary custom value, including an ordinary generator. llmserde does not execute a generator body: a passed application-type check records acceptance of the callback return value, not deferred validation or application rules. Awaitables and async generators are refused. Keep validation in the synchronous callback before returning a lazy value.

## Confidential diagnostics

For confidential input, pass `capture_error_input=False` to `parse`,
`sanitize`, `validate` or `parse_with_report`. This omits core parser
snapshots and value-bearing validation diagnostics. The default keeps the
existing diagnostics. Successful results contain the application value.
User-supplied decoders control their own logging.
