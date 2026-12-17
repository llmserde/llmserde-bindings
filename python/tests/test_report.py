import json
from pathlib import Path
import llmserde
import pytest


def test_confidential_diagnostics_cover_parser_validator_and_decoder(capsys):
    marker = 'PRIVATE_JOURNAL_FIXTURE'
    options = {'capture_error_input': False}
    malformed = '{"' + marker + '": !}'
    for parse in (llmserde.parse, llmserde.sanitize):
        with pytest.raises(llmserde.LlmSerdeError) as error:
            parse(malformed, **options)
        assert marker not in str(error.value)
    assert llmserde.parse_with_report(malformed, **options)['status'] == 'rejected'
    schema = {'type': 'integer'}
    with pytest.raises(llmserde.LlmSerdeError, match=marker):
        llmserde.validate(json.dumps(marker), schema)
    with pytest.raises(llmserde.LlmSerdeError, match='^validation failed$'):
        llmserde.validate(json.dumps(marker), schema, **options)
    assert llmserde.validate('1', schema, **options) == 1

    def refuse(value):
        raise ValueError(value)

    rejected = llmserde.parse_with_report(json.dumps(marker), decoder=refuse, **options)
    assert rejected['error']['code'] == 'application_type_rejected'
    assert marker not in json.dumps(rejected)
    out, err = capsys.readouterr()
    assert marker not in out + err

def same_json(actual, expected):
    """Compare JSON kinds; booleans never equal numbers. Int/float may agree."""
    if expected is None:
        return actual is None
    if type(expected) is bool:
        return type(actual) is bool and actual is expected
    if type(expected) in (int, float):
        if type(actual) not in (int, float):
            return False
        # Non-finite floats are not JSON numbers. Reflexive NaN/Infinity must
        # never create a successful envelope comparison.
        return actual == expected and actual not in (float('inf'), float('-inf'))
    if type(expected) is str:
        return type(actual) is str and actual == expected
    if type(expected) is list:
        return type(actual) is list and len(actual) == len(expected) and all(
            same_json(a, e) for a, e in zip(actual, expected))
    if type(expected) is dict:
        return type(actual) is dict and all(type(k) is str for k in actual) and all(
            type(k) is str for k in expected) and actual.keys() == expected.keys() and all(
            same_json(actual[k], expected[k]) for k in expected)
    return False


CASES = json.loads((Path(__file__).resolve().parents[3] / 'llmserde/contract/acceptance-cases.json').read_text(encoding='utf-8'))

@pytest.mark.parametrize('whitespace', [' ', '\t', '\n', '\r', '\r\n'])
def test_json_whitespace_is_not_normalization(whitespace):
    raw = '{' + whitespace + '"a":1,' + whitespace + '"b":2' + whitespace + '}'
    result = llmserde.parse_with_report(raw)
    assert result['status'] == 'accepted'
    assert result['value'] == {'a': 1, 'b': 2}
    assert result['report']['checks']['original_syntax'] == 'passed'
    assert result['report']['transformations']['operations'] == []

@pytest.mark.parametrize('case', CASES, ids=lambda c: c['id'])
def test_shared_reports(case):
    result = llmserde.parse_with_report(case['raw'], repair_truncation=case.get('repair', False), salvage_nested=case.get('salvage', False), candidate_selection=case.get('selection', 'reject_ambiguous'))
    schema = json.loads((Path(__file__).resolve().parents[3] / 'llmserde/contract/acceptance-report.schema.json').read_text(encoding='utf-8'))
    llmserde.validate(json.dumps(result), schema)
    expected = json.loads((Path(__file__).resolve().parents[3] / 'llmserde/contract/expected-envelopes.json').read_text(encoding='utf-8'))
    assert same_json(result, expected[case['id']])
    assert result['status'] == case['status']
    if result['status'] == 'accepted':
        assert same_json(result['value'], case['value'])
        for field, expected in [('was_repaired','repaired'),('was_salvaged','salvaged'),('was_extracted','extracted')]:
            assert result['report']['outcome'][field] == case[expected]
    else:
        assert result['error']['code'] == case['code']
    assert result['report']['preservation']['status'] == 'unknown'
    assert result['report']['checks']['schema'] == 'not_run'


def test_runtime_type_composition_retains_report():
    def decode(value):
        if type(value.get('a')) is not int:
            raise ValueError('expected integer a')
        return value['a']
    result = llmserde.parse_with_report('{"a":1,}', decoder=decode)
    assert result['value'] == 1
    assert result['report']['checks']['application_type'] == 'passed'
    failed = llmserde.parse_with_report('{"a":"x"}', decoder=decode)
    assert failed['status'] == 'rejected'
    assert failed['error']['stage'] == 'application_type'
    assert failed['report']['checks']['deserialization'] == 'passed'
    assert 'value' not in failed


def test_decoder_does_not_swallow_process_interrupts():
    def interrupt(_):
        raise KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):
        llmserde.parse_with_report('42', decoder=interrupt)


def test_documented_python_quickstart():
    import re
    source = (Path(__file__).resolve().parents[3] / 'llmserde/docs/GETTING_STARTED.md').read_text(encoding='utf-8')
    exec(re.search(r"```python\n(.*?)```", source, re.S).group(1), {})


def test_async_decoder_result_is_not_accepted_as_a_checked_value():
    async def check(value):
        return value
    result = llmserde.parse_with_report('42', decoder=check)
    # Close the old implementation's leaked coroutine while testing its failure.
    if result['status'] == 'accepted':
        result['value'].close()
    assert result['status'] == 'rejected'
    assert result['report']['checks']['application_type'] == 'failed'
    assert result['report']['checks']['deserialization'] == 'passed'


def test_selection_precedes_application_decoder():
    called = []
    def decode(value):
        called.append(value)
        if type(value.get('workspace')) is not int:
            raise ValueError('integer required')
        return value['workspace']
    raw = '{"workspace":"x"} {"workspace":7}'
    result = llmserde.parse_with_report(raw, decoder=decode)
    assert result['error']['code'] == 'ambiguous_candidates'
    assert called == []
    result = llmserde.parse_with_report(raw, candidate_selection='first', decoder=decode)
    assert result['error']['stage'] == 'application_type'
    assert result['error']['input_span'] == [0, 17]
    assert len(called) == 1
    assert llmserde.parse_with_report(raw, candidate_selection='last', decoder=decode)['value'] == 7


def test_repair_does_not_enable_salvage_in_value_helper():
    assert llmserde.parse('{"args":[1,2]', repair_truncation=True) == {'args': [1,2]}


def test_consumer_refusal_preserves_upstream_disposition():
    def refuse(_):
        raise ValueError('consumer refuses recovery')
    r = llmserde.parse_with_report('[1', repair_truncation=True, decoder=refuse)
    assert r['status'] == 'rejected'
    assert r['error'].get('upstream_disposition') == 'recovered'
    assert r['report']['outcome']['was_repaired'] is True

@pytest.mark.parametrize('actual,expected', [
    ({'value': {'a': True}}, {'value': {'a': 1}}),
    ({'value': False}, {'value': 0}),
    ({'value': [1, None]}, {'value': [True, None]}),
    ({}, {'value': None}),
    ({'value': []}, {'value': {}}),
])
def test_complete_envelope_oracle_rejects_changed_json_kinds(actual, expected):
    assert not same_json(actual, expected)


def test_complete_envelope_oracle_allows_equivalent_finite_numbers():
    assert same_json({'value': [1, 0.5, None]}, {'value': [1.0, 0.5, None]})


def test_plain_generator_is_an_opaque_caller_owned_value():
    entered = []
    def decode(value):
        entered.append(True)
        yield value
    result = llmserde.parse_with_report('42', decoder=decode)
    assert result['status'] == 'accepted'
    assert result['report']['preservation']['status'] == 'unknown'
    assert entered == []
    result['value'].close()

def test_async_generator_is_refused_without_running_body():
    entered = []
    async def decode(value):
        entered.append(True)
        yield value
    result = llmserde.parse_with_report('42', decoder=decode)
    assert result['status'] == 'rejected'
    assert result['report']['checks']['application_type'] == 'failed'
    assert entered == []

def test_spans_are_utf8_byte_offsets_not_str_indices():
    raw = 'é 😀 {"a":1}'
    span = llmserde.parse_with_report(raw)['report']['selection']['input_span']
    assert span == [8, len(raw.encode('utf-8'))]
    assert raw.encode('utf-8')[span[0]:span[1]] == b'{"a":1}'
    assert raw[span[0]:span[1]] != '{"a":1}'
