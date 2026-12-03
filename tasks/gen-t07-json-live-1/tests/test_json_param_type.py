import pytest
import click
import json

def test_json_type_parsing():
    from click.types import JSON
    assert JSON.convert('{"a": 1}', None, None) == {"a": 1}
    assert JSON.convert('[1, 2, 3]', None, None) == [1, 2, 3]
    assert JSON.convert('"string"', None, None) == "string"
    assert JSON.convert('123', None, None) == 123
    assert JSON.convert('true', None, None) is True
    assert JSON.convert('null', None, None) is None

def test_json_type_invalid():
    from click.types import JSON
    with pytest.raises(click.BadParameter, match="is not valid JSON"):
        JSON.convert('invalid', None, None)

def test_json_type_name():
    from click.types import JSON
    assert JSON.name == "json"

def test_json_type_repr():
    from click.types import JSON
    assert repr(JSON) == "JSON"

def test_json_type_already_parsed():
    from click.types import JSON
    val = {"x": 1}
    assert JSON.convert(val, None, None) is val

def test_json_type_integration():
    @click.command()
    @click.option('--data', type=click.JSON)
    def cmd(data):
        click.echo(json.dumps(data))
    runner = click.testing.CliRunner()
    result = runner.invoke(cmd, ['--data', '{"foo": "bar"}'])
    assert result.exit_code == 0
    assert json.loads(result.output.strip()) == {"foo": "bar"}

@pytest.mark.parametrize("bad_const", ["NaN", "Infinity", "-Infinity", '{"a": NaN}'])
def test_json_type_rejects_nonstandard_constants(bad_const):
    from click.types import JSON
    with pytest.raises(click.BadParameter, match="is not valid JSON"):
        JSON.convert(bad_const, None, None)