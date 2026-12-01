import pytest
import click

def test_regex_param_type_success():
    from click.types import RegexParamType
    regex = RegexParamType(r"^\d{3}$")
    assert regex.convert("123", None, None) == "123"

def test_regex_param_type_failure():
    from click.types import RegexParamType
    pattern = r"^\d{3}$"
    regex = RegexParamType(pattern)
    with pytest.raises(click.BadParameter) as exc:
        regex.convert("abc", None, None)
    assert "abc" in str(exc.value)
    assert repr(pattern) in str(exc.value)
    assert "does not match" in str(exc.value)

def test_regex_param_type_custom_message():
    from click.types import RegexParamType
    regex = RegexParamType(r"^\d{3}$", message="Invalid format")
    with pytest.raises(click.BadParameter, match="Invalid format"):
        regex.convert("abc", None, None)

def test_regex_param_type_repr():
    from click.types import RegexParamType
    regex = RegexParamType(r"^[a-z]+$")
    assert repr(regex) == "Regex('^[a-z]+$')"

def test_regex_param_type_name():
    from click.types import RegexParamType
    regex = RegexParamType(r"^[a-z]+$")
    assert regex.name == "regex"

def test_regex_param_type_integration():
    from click.types import RegexParamType
    @click.command()
    @click.option('--code', type=RegexParamType(r'^[A-Z]{2}$'))
    def cli(code):
        click.echo(code)
    
    runner = click.testing.CliRunner()
    result = runner.invoke(cli, ['--code', 'AB'])
    assert result.exit_code == 0
    assert result.output.strip() == 'AB'

def test_regex_param_type_integration_fail():
    from click.types import RegexParamType
    @click.command()
    @click.option('--code', type=RegexParamType(r'^[A-Z]{2}$'))
    def cli(code):
        click.echo(code)
    
    runner = click.testing.CliRunner()
    result = runner.invoke(cli, ['--code', '123'])
    assert result.exit_code != 0
    assert '123' in result.output
    assert 'does not match' in result.output