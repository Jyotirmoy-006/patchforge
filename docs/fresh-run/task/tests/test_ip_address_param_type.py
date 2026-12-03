import pytest
import click
import ipaddress

def test_ip_address_valid():
    from click.types import IPAddress
    param = IPAddress()
    assert param.convert("127.0.0.1", None, None) == "127.0.0.1"
    assert param.convert("::1", None, None) == "::1"
    assert param.convert(ipaddress.ip_address('127.0.0.1'), None, None) == '127.0.0.1'
    assert param.convert(ipaddress.ip_address('::1'), None, None) == '::1'

def test_ip_address_invalid():
    from click.types import IPAddress
    param = IPAddress()
    with pytest.raises(click.BadParameter) as exc:
        param.convert("not-an-ip", None, None)
    assert str(exc.value).startswith(repr('not-an-ip') + ' is not a valid IP address.')

def test_ip_address_repr():
    from click.types import IPAddress
    assert repr(IPAddress()) == "IPAddress()"

def test_ip_address_name():
    from click.types import IPAddress
    assert IPAddress().name == "ip address"

def test_ip_address_integration():
    from click.types import IPAddress
    @click.command()
    @click.option("--ip", type=IPAddress())
    def cli(ip):
        click.echo(ip)

    runner = click.testing.CliRunner()
    result = runner.invoke(cli, ["--ip", "192.168.1.1"])
    assert result.exit_code == 0
    assert result.output.strip() == "192.168.1.1"

def test_ip_address_integration_fail():
    from click.types import IPAddress
    @click.command()
    @click.option("--ip", type=IPAddress())
    def cli(ip):
        click.echo(ip)

    runner = click.testing.CliRunner()
    result = runner.invoke(cli, ["--ip", "999.999.999.999"])
    assert result.exit_code != 0
    assert "is not a valid IP address" in result.output
    assert "'999.999.999.999'" in result.output