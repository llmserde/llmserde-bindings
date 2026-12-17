"""The type stub must describe the extension that ships beside it.

`llmserde.pyi` typed `validate`'s schema parameter as `str` while the PyO3
boundary takes a `dict`, so a type checker rejected the only call that works
and approved one that raises `TypeError`. A stub is a promise the runtime has
no way to keep on its own; this is what checks it.

Run after building the extension:

    maturin develop
    pytest tests/
"""

from __future__ import annotations

import ast
import inspect
import pathlib

import pytest

import llmserde

STUB = pathlib.Path(__file__).resolve().parent.parent / "llmserde.pyi"

# One value per annotation the stub uses, so a declared parameter type can be
# turned into an argument and actually passed.
SAMPLES: dict[str, object] = {
    "str": '{"key": "value"}',
    "bool": False,
    "dict[str, Any]": {"type": "object"},
}


def stub_functions() -> list[ast.FunctionDef]:
    tree = ast.parse(STUB.read_text())
    return [node for node in tree.body if isinstance(node, ast.FunctionDef)]


def test_the_stub_exists_and_declares_something():
    functions = stub_functions()
    assert functions, "the stub declares no functions -- it is not being parsed"


@pytest.mark.parametrize("function", stub_functions(), ids=lambda f: f.name)
def test_every_stubbed_function_exists_at_runtime(function: ast.FunctionDef):
    assert hasattr(llmserde, function.name), (
        f"the stub declares {function.name}(), which the extension does not export"
    )
    assert callable(getattr(llmserde, function.name))


@pytest.mark.parametrize("function", stub_functions(), ids=lambda f: f.name)
def test_the_runtime_accepts_the_types_the_stub_declares(function: ast.FunctionDef):
    """Call each function with arguments of exactly the declared types.

    A `TypeError` here means the stub is describing a call the extension
    rejects, which is the defect this test exists for. Any other exception is
    the function's own business -- a schema that does not match, say -- and is
    not evidence about the signature.
    """
    arguments = []
    for parameter in function.args.args:
        annotation = ast.unparse(parameter.annotation) if parameter.annotation else None
        assert annotation is not None, (
            f"{function.name}({parameter.arg}) has no annotation, so the stub "
            f"promises nothing checkable"
        )
        assert annotation in SAMPLES, (
            f"{function.name}({parameter.arg}: {annotation}) uses a type this "
            f"test has no sample for; add one to SAMPLES"
        )
        arguments.append(SAMPLES[annotation])

    try:
        getattr(llmserde, function.name)(*arguments)
    except TypeError as error:
        pytest.fail(
            f"{function.name}{inspect.signature(getattr(llmserde, function.name))} "
            f"rejects the argument types its stub declares: {error}"
        )
    except Exception:  # noqa: BLE001 - any non-TypeError says nothing about types
        pass


def test_validate_takes_a_dict_not_a_json_string():
    """The specific disagreement, pinned so it cannot come back."""
    schema = {"type": "object", "properties": {"key": {"type": "string"}}}
    assert llmserde.validate('{"key": "value"}', schema) == {"key": "value"}

    with pytest.raises(TypeError):
        llmserde.validate('{"key": "value"}', '{"type": "object"}')
