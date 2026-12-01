import click
from click.exceptions import BadParameter

def test_validate_regex_success():
    from click.decorators import validate_regex

    @click.command()
    @validate_regex("--text", match=r"^[a-z]+$")
    def cli(text):
        click.echo(text)

    runner = click.testing.CliRunner()
    result = runner.invoke(cli, ["--text", "hello"])
    assert result.exit_code == 0
    assert result.output.strip() == "hello"

def test_validate_regex_failure():
    from click.decorators import validate_regex

    @click.command()
    @validate_regex("--text", match=r"^[a-z]+$")
    def cli(text):
        click.echo(text)

    runner = click.testing.CliRunner()
    result = runner.invoke(cli, ["--text", "HELLO123"])
    assert result.exit_code != 0
    assert "does not match" in result.output

def test_validate_regex_custom_message():
    from click.decorators import validate_regex

    @click.command()
    @validate_regex("--num", match=r"^\d+$", message="Must be digits only.")
    def cli(num):
        click.echo(num)

    runner = click.testing.CliRunner()
    result = runner.invoke(cli, ["--num", "abc"])
    assert result.exit_code != 0
    assert "Must be digits only." in result.output
