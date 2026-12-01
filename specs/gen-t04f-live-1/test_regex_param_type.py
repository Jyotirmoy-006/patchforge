import pytest
import click

def test_regex_param_type_match():
    from click.types import RegexParamType
    param = RegexParamType(r"^\d{3}$")
    assert param.convert("123", None, None) == "123"

def test_regex_param_type_fail():
    from click.types import RegexParamType
    param = RegexParamType(r"^\d{3}$")
    with pytest.raises(click.BadParameter) as exc:
        param.convert("abc", None, None)
    assert "is not a valid match for pattern" in str(exc.value)
    assert "'abc'" in str(exc.value)
    assert "'^\\d{3}$'" in str(exc.value)

def test_regex_param_type_custom_message():
    from click.types import RegexParamType
    param = RegexParamType(r"^\d{3}$", message="Must be 3 digits")
    with pytest.raises(click.BadParameter) as exc:
        param.convert("abc", None, None)
    assert str(exc.value) == "Must be 3 digits"

def test_regex_param_type_repr():
    from click.types import RegexParamType
    param = RegexParamType(r"^[a-z]+$")
    assert repr(param) == "RegexParamType('^[a-z]+$')"

def test_regex_param_type_name():
    from click.types import RegexParamType
    param = RegexParamType(r".*")
    assert param.name == "regex"