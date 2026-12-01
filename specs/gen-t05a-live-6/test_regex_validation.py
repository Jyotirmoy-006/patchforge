import re
import click

def test_regex_type_valid():
    from click.types import RegexType
    t = RegexType(r"^[a-z]+$")
    assert t.convert("hello", None, None) == "hello"

def test_regex_type_invalid():
    from click.types import RegexType
    t = RegexType(r"^[0-9]+$")
    try:
        t.convert("abc", None, None)
        assert False, "Expected BadParameter"
    except click.BadParameter as e:
        assert "does not match" in str(e)
        assert "^[0-9]+$" in str(e)

def test_regex_type_name():
    from click.types import RegexType
    t = RegexType(r"a")
    assert t.name == "regex"

def test_regex_type_repr():
    from click.types import RegexType
    t = RegexType(r"^\d+$")
    assert repr(t) == f"<RegexType {r"^\d+$"!r}>"

def test_regex_type_compiled():
    from click.types import RegexType
    pat = re.compile(r"^yes|no$")
    t = RegexType(pat)
    assert t.convert("yes", None, None) == "yes"
