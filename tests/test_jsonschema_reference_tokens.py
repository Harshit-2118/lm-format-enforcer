from copy import deepcopy

import pytest

from lmformatenforcer import JsonSchemaParser
from lmformatenforcer.tokenenforcer import TokenEnforcer, TokenEnforcerTokenizerData


def accepts(parser, text):
    for character in text:
        if character not in parser.get_allowed_characters():
            return False
        parser = parser.add_character(character)
    return parser.can_end()


@pytest.mark.parametrize("container", ["$defs", "definitions"])
@pytest.mark.parametrize(
    "name,token",
    [
        ("a/b", "a~1b"),
        ("a~b", "a~0b"),
        ("~1", "~01"),
        ("~0", "~00"),
        ("~/~1", "~0~1~01"),
        ("Plain", "Plain"),
    ],
)
def test_definition_reference_decodes_pointer_token(container, name, token):
    schema = {container: {name: {"type": "string"}}, "$ref": f"#/{container}/{token}"}
    original = deepcopy(schema)
    parser = JsonSchemaParser(schema)
    assert accepts(parser, '"ok"')
    assert not accepts(parser, "12")
    assert schema == original


@pytest.mark.parametrize("container", ["$defs", "definitions"])
@pytest.mark.parametrize("name,token", [("a/b", "a~1b"), ("~1", "~01")])
def test_reference_does_not_select_a_literal_encoded_name(container, name, token):
    schema = {
        container: {name: {"type": "string"}, token: {"type": "integer"}},
        "$ref": f"#/{container}/{token}",
    }
    parser = JsonSchemaParser(schema)
    assert accepts(parser, '"ok"')
    assert not accepts(parser, "12")


@pytest.mark.parametrize("container", ["$defs", "definitions"])
@pytest.mark.parametrize("in_array", [False, True])
def test_escaped_reference_in_nested_schema(container, in_array):
    value_schema = {"$ref": f"#/{container}/a~1b"}
    if in_array:
        value_schema = {"type": "array", "items": value_schema}
    schema = {
        container: {"a/b": {"type": "string"}},
        "type": "object",
        "properties": {"value": value_schema},
        "required": ["value"],
    }
    good = '{"value":["ok"]}' if in_array else '{"value":"ok"}'
    bad = '{"value":[12]}' if in_array else '{"value":12}'
    assert accepts(JsonSchemaParser(schema), good)
    assert not accepts(JsonSchemaParser(schema), bad)


def test_escaped_definition_reference_reaches_token_enforcer():
    characters = ['"', "o", "k", "1", "2"]
    eos_id = len(characters)
    tokenizer = TokenEnforcerTokenizerData(
        [(i, c, False) for i, c in enumerate(characters)],
        lambda ids: "".join(characters[i] for i in ids),
        eos_id,
        False,
        eos_id + 1,
    )
    schema = {
        "$defs": {"a/b": {"type": "string"}, "a~1b": {"type": "integer"}},
        "$ref": "#/$defs/a~1b",
    }
    enforcer = TokenEnforcer(tokenizer, JsonSchemaParser(schema))
    allowed = enforcer.get_allowed_tokens([])
    assert allowed.is_token_allowed(characters.index('"'))
    assert not allowed.is_token_allowed(characters.index("1"))
    prefix = []
    for character in '"ok"':
        token_id = characters.index(character)
        assert enforcer.get_allowed_tokens(prefix).is_token_allowed(token_id)
        prefix.append(token_id)
    assert enforcer.get_allowed_tokens(prefix).is_token_allowed(eos_id)
