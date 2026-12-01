import click


def test_result_assertions_success():
    from click.testing import CliRunner, ResultAssertions

    @click.command()
    def cli():
        click.echo("Hello World")

    runner = CliRunner()
    result = runner.invoke(cli)
    assert isinstance(result, ResultAssertions) or hasattr(result, "assert_success")
    result.assert_success()
    result.assert_exit_code(0)
    result.assert_output_contains("Hello World")


def test_result_assertions_failure_exit_code():
    from click.testing import CliRunner

    @click.command()
    def cli():
        click.echo("Error occurred", err=True)
        raise click.Abort()

    runner = CliRunner()
    result = runner.invoke(cli)
    result.assert_exit_code(1)
    result.assert_error_contains("Error occurred")


def test_result_assertions_output_missing():
    from click.testing import CliRunner

    @click.command()
    def cli():
        click.echo("Foo")

    runner = CliRunner()
    result = runner.invoke(cli)
    try:
        result.assert_output_contains("Bar")
        assert False, "Expected AssertionError"
    except AssertionError as e:
        assert "Bar" in str(e)


def test_result_assertions_success_failure():
    from click.testing import CliRunner

    @click.command()
    def cli():
        import sys
        sys.exit(2)

    runner = CliRunner()
    result = runner.invoke(cli)
    try:
        result.assert_success()
        assert False, "Expected AssertionError"
    except AssertionError as e:
        assert "exit code 0" in str(e)
