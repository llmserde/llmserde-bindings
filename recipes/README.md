# Keep your SDK; validate the parsing result

These executable recipes are owned by the bindings repository. They use the
existing callback APIs and require separately installed **Pydantic 2.13.5** or
**Zod 4.5.4**. Neither dependency is added to the llmserde wheel/npm runtime, and
neither recipe calls a model. The conformance SDK bridge is a different experiment.

Create a fresh Python environment, install the identified llmserde wheel plus
`--require-hashes -r recipes/requirements.txt`, and run `pydantic_recipe.py` with that environment's Python.
For Node, create an empty consumer, install the identified root and matching
platform tarballs plus `zod@4.5.4`, copy `zod_recipe.cjs` into that consumer and run
it with Node. Initial dependency acquisition can use the network; execution is
offline. These are local-artifact instructions, not a registry-publication claim.

Both recipes exercise acceptance, invalid types, missing fields, unknown fields,
ambiguity and an application refusing recovery. Every field is required, coercion
is disabled, and no default values are inserted. Pydantic explicitly serializes
the accepted model with `model_dump(mode='json')`; Zod returns its parsed object.
These choices do not establish preservation: coverage remains **unknown**.

Callback validation is recorded as `application_type`, not parser-owned JSON
Schema validation. `schema` and `application_rules` remain `not_run`. The final
application decision is outside the upstream envelope: refusing a recovered value
does not rewrite its original accepted/recovered report. Callback rejection keeps
`error.upstream_disposition`. Model completion/authorization belong to the caller.

The report profile checks portable numeric limits before the callback. These
recipes do not weaken that policy to accommodate a validator's wider numeric
range. They do not cover arbitrary Pydantic/Zod models or serialization choices.

Primary API references:
[Pydantic strict validation](https://pydantic.dev/docs/validation/latest/concepts/strict_mode/)
and [Zod strict objects and validation](https://zod.dev/api).

Representation boundary: Python's strict integer validator rejects the float
`2.0`; JavaScript represents `2` and `2.0` as the same Number, so Zod's integer
check accepts it. Both cases are asserted. These recipes do not claim identical
application-type decisions for representations the runtimes cannot distinguish.
The upstream parser policy and unknown preservation status remain unchanged.
CI runs supplemental source-module recipe checks; fresh installed-artifact
execution is identified separately in release evidence.

The Python requirements include resolved wheel hashes for CPython 3.12/Linux x64;
other environments need separately reviewed hashes. The Node recipe includes an
npm lock for Zod; neither lock includes the native llmserde artifact, whose hash
and source are recorded separately.

Native artifact identity — hash and source — is recorded separately from
recipe source and validator versions when `pydantic_recipe.py` and
`zod_recipe.cjs` are run against an installed wheel and platform tarball.

## Strict whole-input admission

`strict_recipe.py` shows how an application that requires strict JSON keeps
that boundary when it adopts llmserde. The native default profile is
normalized: it accepts fenced, prose-wrapped and trailing-comma input and
reports doing so. Replacing `json.loads` with llmserde alone would widen what
the application accepts, so the recipe reads the report: `disposition` must be
`accepted`, `checks.original_syntax` must be `passed`, only JSON whitespace may
surround the selected span (UTF-8 byte offsets), and no transformation other
than candidate selection may appear. `outcome.was_extracted` records fence
origin only and is not used as evidence of prose extraction.

The decoder uses `StrictBool` for exact booleans: with Pydantic 2.13.5 a strict
`Literal[True]` field accepts JSON `1` and `1.0` (asserted as a control). No
JSON at all is `no_valid_output`, distinct from a valid empty `items` list.
Duplicate members are refused by the parser before the decoder runs. The native
envelope is returned unchanged next to the separate `application` decision. Run
`python -m pytest -q recipes/tests` in the Pydantic recipe environment.
