import click

def test_command_alias_basic(runner):
    from click.core import CommandAlias

    @click.group()
    def cli():
        pass

    @cli.command()
    def original():
        click.echo("original invoked")

    cli.add_command(CommandAlias("alias-cmd", original))

    result = runner.invoke(cli, ["alias-cmd"])
    assert result.exit_code == 0
    assert "original invoked" in result.output


def test_command_alias_help(runner):
    from click.core import CommandAlias

    @click.group()
    def cli():
        pass

    @cli.command(help="Help for original.")
    def original():
        pass

    cli.add_command(CommandAlias("alias-cmd", original))

    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "alias-cmd" in result.output
    assert "Help for original." in result.output


def test_command_alias_repr():
    from click.core import CommandAlias

    cmd = click.Command("foo")
    alias = CommandAlias("bar", cmd)
    assert repr(alias) == "<CommandAlias bar>"


def test_command_alias_custom_help_and_params(runner):
    from click.core import CommandAlias

    @click.group()
    def cli():
        pass

    @cli.command(help="Custom help", short_help="Custom short help")
    @click.option("--count", default=1)
    def original(count):
        click.echo(f"count: {count}")

    alias = CommandAlias("alias-cmd", original, help="Override help", short_help="Override short help")
    cli.add_command(alias)

    result = runner.invoke(cli, ["alias-cmd", "--count", "5"])
    assert result.exit_code == 0
    assert "count: 5" in result.output

    result_help = runner.invoke(cli, ["--help"])
    assert result_help.exit_code == 0
    assert "Override short help" in result_help.output

    result_subhelp = runner.invoke(cli, ["alias-cmd", "--help"])
    assert result_subhelp.exit_code == 0
    assert "Override help" in result_subhelp.output


def test_command_alias_surviving_mutants_coverage(runner):
    from click.core import CommandAlias

    @click.group()
    def cli():
        pass

    @cli.command(help="", short_help="")
    def original():
        click.echo("invoked without help")

    alias_default = CommandAlias("alias-default", original)
    cli.add_command(alias_default)

    res = runner.invoke(cli, ["alias-default"])
    assert res.exit_code == 0

    # Test explicit conditions for 'is not' vs 'is' and fallback to target command short_help / make_parser
    assert alias_default.short_help is None
    assert alias_default.help is None
