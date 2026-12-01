import pytest
import click
from click.types import Regex

def test_regex_match():
    param = Regex(r"^\d{3}$")
    assert param.convert("123", None, None) == "123"

def test_regex_mismatch():
    param = Regex(r"^\d{3}$")
    with pytest.raises(click.BadParameter) as exc:
        param.convert("abc", None, None)
    assert "does not match the pattern" in str(exc.value)

def test_regex_custom_message():
    param = Regex(r"^\d{3}$", message="Invalid format")
    with pytest.raises(click.BadParameter, match="Invalid format"):
        param.convert("abc", None, None)

def test_regex_repr():
    param = Regex(r"[a-z]+")
    assert "Regex('[a-z]+')" in repr(param)

def test_regex_integration():
    @click.command()
    @click.option("--id", type=Regex(r"^[A-Z]{2}-\d{4}$"))
    def cli(id):
        click.echo(id)
    
    runner = click.testing.CliRunner()
    result = runner.invoke(cli, ["--id", "AB-1234"])
    assert result.exit_code == 0
    assert result.output.strip() == "AB-1234"

def test_regex_integration_fail():
    @click.command()
    @click.option("--id", type=Regex(r"^[A-Z]{2}-\d{4}$"))
    def cli(id):
        click.echo(id)
    
    runner = click.testing.CliRunner()
    result = runner.invoke(cli, ["--id", "1234-AB"])
    assert result.exit_code != 0