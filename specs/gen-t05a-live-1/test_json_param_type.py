import pytest
import click

def test_json_type_valid():
    from click.types import JSONParamType
    param = JSONParamType()
    assert param.convert('{"a": 1}', None, None) == {"a": 1}
    assert param.convert('[1, 2, 3]', None, None) == [1, 2, 3]

def test_json_type_invalid():
    from click.types import JSONParamType
    param = JSONParamType()
    with pytest.raises(click.BadParameter, match="is not valid JSON"):
        param.convert('invalid', None, None)

def test_json_type_repr():
    from click.types import JSONParamType
    param = JSONParamType()
    assert repr(param) == "JSON()"

def test_json_type_name():
    from click.types import JSONParamType
    param = JSONParamType()
    assert param.name == "json"

def test_json_type_already_parsed():
    from click.types import JSONParamType
    param = JSONParamType()
    assert param.convert({"a": 1}, None, None) == {"a": 1}

def test_json_public_constant():
    from click.types import JSONParamType
    import click
    assert isinstance(click.JSON, JSONParamType)
    assert click.JSON.name == "json"
