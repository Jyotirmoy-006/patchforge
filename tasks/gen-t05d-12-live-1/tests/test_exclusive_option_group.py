import pytest
import click
from click.core import UsageError

def test_mutually_exclusive_option_success():
    from click import MutuallyExclusiveOption
    @click.command()
    @click.option('--foo', cls=MutuallyExclusiveOption, mutually_exclusive=['bar'])
    @click.option('--bar', cls=MutuallyExclusiveOption, mutually_exclusive=['foo'])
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
    from click import MutuallyExclusiveOption
    @click.command()
    @click.option('--foo', cls=MutuallyExclusiveOption, mutually_exclusive=['bar'])
    @click.option('--bar', cls=MutuallyExclusiveOption, mutually_exclusive=['foo'])
    def cli(foo, bar):
        pass

    runner = click.testing.CliRunner()
    result = runner.invoke(cli, ['--foo', 'val1', '--bar', 'val2'])
    assert result.exit_code != 0
    assert 'mutually exclusive' in result.output.lower()

def test_mutually_exclusive_option_repr():
    from click import MutuallyExclusiveOption
    opt = MutuallyExclusiveOption(['--foo'], mutually_exclusive=['bar'])
    assert 'MutuallyExclusiveOption' in repr(opt)

def test_mutually_exclusive_option_name_attribute():
    from click import MutuallyExclusiveOption
    opt = MutuallyExclusiveOption(['--foo'])
    assert opt.name == 'foo'

def test_mutually_exclusive_option_no_conflict_if_none():
    from click import MutuallyExclusiveOption
    @click.command()
    @click.option('--foo', cls=MutuallyExclusiveOption, mutually_exclusive=['bar'])
    @click.option('--bar', cls=MutuallyExclusiveOption, mutually_exclusive=['foo'])
    def cli(foo, bar):
        click.echo("ok")

    runner = click.testing.CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert 'ok' in result.output