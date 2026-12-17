"""Run against an installed llmserde wheel and pydantic==2.13.5; no model call."""
import json
import llmserde
from pydantic import BaseModel, ConfigDict

class Count(BaseModel):
    # Required field, no default, coercion disabled, unknown fields rejected.
    model_config = ConfigDict(strict=True, extra='forbid')
    count: int


def decode(value):
    # Return an explicitly serialized representation, not a BaseModel hidden in
    # a purported JSON envelope. This callback is application-type validation.
    return Count.model_validate(value, strict=True).model_dump(mode='json')


def accept(raw, *, repair=False):
    upstream = llmserde.parse_with_report(raw, decoder=decode, repair_truncation=repair)
    decision = 'accepted'
    if upstream['status'] == 'rejected': decision = 'rejected_upstream'
    elif upstream['report']['disposition'] == 'recovered': decision = 'rejected_recovery'
    return {'upstream': upstream, 'application_decision': decision}


def verify():
    clean=accept('{"count":2}')
    assert clean['application_decision']=='accepted'
    assert clean['upstream']['value']=={'count':2}
    assert clean['upstream']['report']['checks']['application_type']=='passed'
    assert clean['upstream']['report']['checks']['schema']=='not_run'
    assert clean['upstream']['report']['preservation']['status']=='unknown'
    for raw in ['{"count":"2"}','{"count":true}','{}','{"count":2,"extra":1}']:
        result=accept(raw)['upstream']
        assert result['status']=='rejected'
        assert result['error']['code']=='application_type_rejected'
        assert result['error']['upstream_disposition']=='accepted'
    assert accept('{"count":2.0}')['upstream']['status']=='rejected'
    ambiguous=accept('{"count":2} {"count":3}')
    assert ambiguous['upstream']['status']=='rejected'
    assert ambiguous['upstream']['report']['checks']['application_type']=='not_run'
    recovered=accept('{"count":2',repair=True)
    assert recovered['application_decision']=='rejected_recovery'
    assert recovered['upstream']['status']=='accepted'
    assert recovered['upstream']['report']['disposition']=='recovered'
    print(json.dumps({'clean':clean,'ambiguous':ambiguous,'recovered':recovered},ensure_ascii=False))

if __name__=='__main__': verify()
