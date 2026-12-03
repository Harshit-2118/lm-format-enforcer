import pytest

from lmformatenforcer import CharacterLevelParserConfig, RegexParser
from lmformatenforcer.tokenenforcer import TokenEnforcer, TokenEnforcerTokenizerData


@pytest.mark.parametrize("pattern", [".+", "[^x]+", "(..)*"])
@pytest.mark.parametrize("alphabets", [("abc", "aΣ"), ("aΣ", "abc")])
def test_regex_config_refreshes_cached_alphabet(pattern, alphabets):
    parser = RegexParser(pattern, CharacterLevelParserConfig(alphabet=alphabets[0]))
    parser.get_allowed_characters()
    parser.add_character("a").get_allowed_characters()

    config = CharacterLevelParserConfig(alphabet=alphabets[1])
    parser.config = config
    fresh = RegexParser(pattern, config)

    assert set(parser.get_allowed_characters()) == set(fresh.get_allowed_characters())
    assert set(parser.add_character("a").get_allowed_characters()) == set(
        fresh.add_character("a").get_allowed_characters()
    )


def test_token_enforcer_updates_a_previously_inspected_regex():
    characters = ["a", "Σ", "x"]
    tokenizer = TokenEnforcerTokenizerData(
        [(i, character, False) for i, character in enumerate(characters)],
        lambda ids: "".join(characters[i] for i in ids),
        len(characters),
        False,
        len(characters) + 1,
    )
    parser = RegexParser("[^x]+", CharacterLevelParserConfig(alphabet="a"))
    assert set(parser.get_allowed_characters()) == {"a"}

    enforcer = TokenEnforcer(tokenizer, parser)
    allowed = enforcer.get_allowed_tokens([])
    assert allowed.is_token_allowed(characters.index("a"))
    assert allowed.is_token_allowed(characters.index("Σ"))
    assert not allowed.is_token_allowed(characters.index("x"))

    allowed = enforcer.get_allowed_tokens([characters.index("Σ")])
    assert allowed.is_token_allowed(len(characters))


def test_regex_config_preserves_literal_constraints():
    parser = RegexParser("a[xy]", CharacterLevelParserConfig(alphabet="axy"))
    assert set(parser.get_allowed_characters()) == {"a"}
    assert set(parser.add_character("a").get_allowed_characters()) == {"x", "y"}

    parser.config = CharacterLevelParserConfig(alphabet="Σ")
    assert set(parser.get_allowed_characters()) == {"a"}
    assert set(parser.add_character("a").get_allowed_characters()) == {"x", "y"}
