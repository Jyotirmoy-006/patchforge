import warnings
import click

def test_deprecated_option_default_warning(runner):
    @click.command()
    @click.deprecated_option("--foo")
    def cli(foo):
        click.echo(f"foo={foo}")

    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        result = runner.invoke(cli, ["--foo", "bar"])
        assert result.exit_code == 0
        assert "foo=bar" in result.output
        assert len(w) == 1
        assert issubclass(w[0].category, DeprecationWarning)
        assert "deprecated" in str(w[0].message)

def test_deprecated_option_custom_message(runner):
    @click.command()
    @click.deprecated_option("--baz", deprecated="Custom warning message for baz.")
    def cli(baz):
        click.echo(f"baz={baz}")

    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        result = runner.invoke(cli, ["--baz", "123"])
        assert result.exit_code == 0
        assert "baz=123" in result.output
        assert len(w) == 1
        assert issubclass(w[0].category, DeprecationWarning)
        assert "Custom warning message for baz." in str(w[0].message)

def test_deprecated_option_not_used(runner):
    @click.command()
    @click.deprecated_option("--foo")
    def cli(foo):
        click.echo("no foo")

    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        result = runner.invoke(cli, [])
        assert result.exit_code == 0
        assert "no foo" in result.output
        assert len(w) == 0
