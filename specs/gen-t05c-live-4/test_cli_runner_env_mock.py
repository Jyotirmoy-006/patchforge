import os
import click

def test_cli_runner_env_basic():
    from click.testing import CliRunnerEnv
    @click.command()
    @click.option("--name", envvar="TEST_ENV_VAR")
    def hello(name):
        click.echo(f"Hello {name}!")

    runner = CliRunnerEnv(env_vars={"TEST_ENV_VAR": "World"})
    result = runner.invoke(hello)
    assert result.exit_code == 0
    assert "Hello World!" in result.output

def test_cli_runner_env_override():
    from click.testing import CliRunnerEnv
    os.environ["TEST_ENV_OVERRIDE"] = "global"
    @click.command()
    @click.option("--val", envvar="TEST_ENV_OVERRIDE")
    def show(val):
        click.echo(f"VAL: {val}")

    runner = CliRunnerEnv(env_vars={"TEST_ENV_OVERRIDE": "local"})
    result = runner.invoke(show)
    assert result.exit_code == 0
    assert "VAL: local" in result.output
    assert os.environ["TEST_ENV_OVERRIDE"] == "global"
    del os.environ["TEST_ENV_OVERRIDE"]

def test_cli_runner_env_none_deletion():
    from click.testing import CliRunnerEnv
    os.environ["TEST_ENV_DELETE"] = "exists"
    @click.command()
    def check_env():
        click.echo(str("TEST_ENV_DELETE" in os.environ))

    runner = CliRunnerEnv(env_vars={"TEST_ENV_DELETE": None})
    result = runner.invoke(check_env)
    assert result.exit_code == 0
    assert "False" in result.output
    assert os.environ.get("TEST_ENV_DELETE") == "exists"
    del os.environ["TEST_ENV_DELETE"]

def test_cli_runner_env_combination():
    from click.testing import CliRunnerEnv
    @click.command()
    @click.option("--a", envvar="VAR_A")
    @click.option("--b", envvar="VAR_B")
    def cmd(a, b):
        click.echo(f"{a}-{b}")

    runner = CliRunnerEnv(env={"VAR_A": "A1"}, env_vars={"VAR_B": "B1"})
    result = runner.invoke(cmd)
    assert result.exit_code == 0
    assert "A1-B1" in result.output
