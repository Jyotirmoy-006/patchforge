import pytest
import click
import json

def test_json_param_parsing():
    from click.types import JSONParamType
    param = JSONParamType()
    assert param.convert('{"a": 1}', None, None) == {"a": 1}
    assert param.convert('[1, 2, 3]', None, None) == [1, 2, 3]
    assert param.convert('"string"', None, None) == "string"

def test_json_param_invalid():
    from click.types import JSONParamType
    param = JSONParamType()
    with pytest.raises(click.BadParameter) as exc:
        param.convert('invalid', None, None)
    assert "not valid JSON" in str(exc.value)

def test_json_param_repr():
    from click.types import JSONParamType
    assert repr(JSONParamType()) == "JSON"

def test_json_param_already_parsed():
    from click.types import JSONParamType
    param = JSONParamType()
    val = {"key": "val"}
    assert param.convert(val, None, None) is val

def test_json_integration():
    @click.command()
    @click.option('--data', type=click.JSON)
    def cmd(data):
        click.echo(json.dumps(data))
    
    runner = click.testing.CliRunner()
    result = runner.invoke(cmd, ['--data', '{"foo": "bar"}的照片' if False else '--data', '{"foo": "bar"}'])
    assert result.exit_code == 0
    assert json.loads(result.output.strip()) == {"foo": "bar"}
