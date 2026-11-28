import pytest

import click
from click.testing import CliRunner


def test_duration_seconds():
    assert click.DURATION.name == "duration"
    assert repr(click.DURATION) == "DURATION"
    assert click.DURATION.convert("90s", None, None) == 90
    assert click.DURATION.convert("0s", None, None) == 0
    assert click.DURATION.convert(42, None, None) == 42


def test_duration_minutes():
    assert click.DURATION.convert("5m", None, None) == 300
    assert click.DURATION.convert("1m", None, None) == 60
    assert click.DURATION.convert("120m", None, None) == 7200


def test_duration_combined():
    assert click.DURATION.convert("2h", None, None) == 7200
    assert click.DURATION.convert("1h30m", None, None) == 5400
    assert click.DURATION.convert("1h2m3s", None, None) == 3723
    assert click.DURATION.convert("2h5s", None, None) == 7205


def test_duration_invalid_rejected():
    bad_values = [
        "abc",
        "",
        "5x",
        "-5m",
        "1.5h",
        "30s5m",
        "5m5m",
        "1 h",
        "5M",
        "1h 30m",
        "1h30m ",
        "\u0663s",
        "\uff11s",
        True,
    ]
    for bad in bad_values:
        with pytest.raises(click.BadParameter):
            click.DURATION.convert(bad, None, None)


def test_duration_cli_option():
    @click.command()
    @click.option("--timeout", type=click.DURATION, required=True)
    def cli(timeout: int) -> None:
        click.echo(f"timeout={timeout}")

    runner = CliRunner()
    ok = runner.invoke(cli, ["--timeout", "1h30m"])
    assert ok.exit_code == 0
    assert ok.output == "timeout=5400\n"

    bad = runner.invoke(cli, ["--timeout", "5m5m"])
    assert bad.exit_code != 0
