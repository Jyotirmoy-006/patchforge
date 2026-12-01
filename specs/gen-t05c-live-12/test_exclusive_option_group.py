import pytest

def test_mutually_exclusive_option_success():
    import click
    @click.command()
    @click.option('--foo', cls=click.MutuallyExclusiveOption, mutually_exclusive=['bar'])
    @click.option('--bar', cls=click.MutuallyExclusiveOption, mutually_exclusive=['foo'])
    def cli(foo, bar):
        if foo:
            click.echo(f"foo:{foo}")
        elif bar:
            click.echo(f"bar:{bar}")

    runner = click.testing.CliRunner()
    result = runner.invoke(cli, ['--foo', 'val1'])
    assert result.exit_code == 0
    assert 'foo:val1' in result.output

def test_mutually_exclusive_option_failure():
    import click
    @click.command()
    @click.option('--foo', cls=click.MutuallyExclusiveOption, mutually_exclusive=['bar'])
    @click.option('--bar', cls=click.MutuallyExclusiveOption, mutually_exclusive=['foo'])
    def cli(foo, bar):
        pass

    runner = click.testing.CliRunner()
    result = runner.invoke(cli, ['--foo', 'val1', '--bar', 'val2'])
    assert result.exit_code != 0
    assert 'mutually exclusive' in result.output.lower() or isinstance(result.exception, click.UsageError)

def test_mutually_exclusive_option_repr():
    import click
    opt = click.MutuallyExclusiveOption(['--foo'], mutually_exclusive=['bar'])
    assert 'MutuallyExclusiveOption' in repr(opt)

def test_mutually_exclusive_option_no_conflict():
    import click
    @click.command()
    @click.option('--foo', cls=click.MutuallyExclusiveOption, mutually_exclusive=['bar'])
    @click.option('--bar', cls=click.MutuallyExclusiveOption, mutually_exclusive=['foo'])
    def cli(foo, bar):
        click.echo("none")

    runner = click.testing.CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert 'none' in result.output

def test_mutually_exclusive_option_error_mentions_cls():
    import click
    @click.command()
    @click.option('--foo', cls=click.MutuallyExclusiveOption, mutually_exclusive=['bar'])
    @click.option('--bar', cls=click.MutuallyExclusiveOption, mutually_exclusive=['foo'])
    def cli(foo, bar):
        pass

    runner = click.testing.CliRunner()
    result = runner.invoke(cli, ['--foo', 'val1', '--bar', 'val2'])
    assert result.exit_code != 0
    assert 'cls' in result.output.lower() or isinstance(result.exception, click.UsageError)
