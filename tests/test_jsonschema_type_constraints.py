from copy import deepcopy

import pytest

from lmformatenforcer import JsonSchemaParser
from lmformatenforcer.tokenenforcer import TokenEnforcer, TokenEnforcerTokenizerData

CASES = [
    (
        {"type": ["string", "null"], "minLength": 3},
        [('"a"', False), ('"abc"', True), ("null", True)],
    ),
    (
        {"type": ["string", "null"], "maxLength": 2},
        [('"abc"', False), ('"ab"', True), ("null", True)],
    ),
    (
        {"type": ["string", "null"], "pattern": "^[A-Z]+$"},
        [('"abc"', False), ('"ABC"', True), ("null", True)],
    ),
    (
        {"type": ["array", "null"], "items": {"type": "integer"}},
        [('["x"]', False), ("[1]", True), ("null", True)],
    ),
    (
        {"type": ["array", "null"], "items": {"type": "integer"}, "minItems": 2},
        [("[1]", False), ("[1,2]", True), ("null", True)],
    ),
    (
        {"type": ["array", "null"], "items": {"type": "integer"}, "maxItems": 2},
        [("[1,2,3]", False), ("[1,2]", True), ("null", True)],
    ),
    (
        {
            "type": ["object", "null"],
            "properties": {"name": {"type": "string"}},
            "required": ["name"],
        },
        [
            ("{}", False),
            ('{"name":1}', False),
            ('{"name":"Ada"}', True),
            ("null", True),
        ],
    ),
    (
        {"type": ["object", "null"], "additionalProperties": {"type": "integer"}},
        [('{"n":"x"}', False), ('{"n":1}', True), ("null", True)],
    ),
    (
        {"type": ["string"], "minLength": 2},
        [('"a"', False), ('"ab"', True), ("null", False)],
    ),
]


def accepts(parser, text):
    for character in text:
        if character not in parser.get_allowed_characters():
            return False
        parser = parser.add_character(character)
    return parser.can_end()


@pytest.mark.parametrize(
    "schema,text,expected", [(s, t, e) for s, texts in CASES for t, e in texts]
)
def test_type_arrays_preserve_constraints(schema, text, expected):
    original_schema = deepcopy(schema)
    assert accepts(JsonSchemaParser(schema), text) == expected
    assert schema == original_schema


def test_nested_type_array_preserves_referenced_item_schema():
    schema = {
        "$defs": {"Name": {"type": "string", "pattern": "^[A-Z]+$"}},
        "type": "object",
        "properties": {
            "names": {
                "type": ["array", "null"],
                "items": {"$ref": "#/$defs/Name"},
            }
        },
        "required": ["names"],
    }
    for text, expected in [
        ('{"names":["abc"]}', False),
        ('{"names":["ABC"]}', True),
        ('{"names":null}', True),
    ]:
        assert accepts(JsonSchemaParser(schema), text) == expected


def test_type_array_constraints_reach_token_enforcer():
    characters = list(dict.fromkeys('"abcnul'))
    eos_id = len(characters)
    tokenizer = TokenEnforcerTokenizerData(
        [(i, c, False) for i, c in enumerate(characters)],
        lambda ids: "".join(characters[i] for i in ids),
        eos_id,
        False,
        eos_id + 1,
    )
    enforcer = TokenEnforcer(
        tokenizer, JsonSchemaParser({"type": ["string", "null"], "minLength": 3})
    )
    prefix = []
    for character in '"abc"':
        allowed = enforcer.get_allowed_tokens(prefix)
        if len(prefix) in (1, 2, 3):
            assert not allowed.is_token_allowed(characters.index('"'))
            assert not allowed.is_token_allowed(eos_id)
        token_id = characters.index(character)
        assert allowed.is_token_allowed(token_id)
        prefix.append(token_id)
    assert enforcer.get_allowed_tokens(prefix).is_token_allowed(eos_id)
