import pytest
import click
import ipaddress

def test_ip_address_valid():
    from click.types import IPAddress
    ip_type = IPAddress()
    assert ip_type.convert("127.0.0.1", None, None) == ipaddress.IPv4Address("127.0.0.1")
    assert ip_type.convert("::1", None, None) == ipaddress.IPv6Address("::1")

def test_ip_address_invalid():
    from click.types import IPAddress
    ip_type = IPAddress()
    with pytest.raises(click.BadParameter) as exc:
        ip_type.convert("not-an-ip", None, None)
    assert "not a valid IP address" in str(exc.value)

def test_ip_address_name():
    from click.types import IPAddress
    assert IPAddress().name == "ip address"

def test_ip_address_repr():
    from click.types import IPAddress
    assert repr(IPAddress()) == "IPAddress()"

def test_ip_address_already_converted():
    from click.types import IPAddress
    ip_type = IPAddress()
    val = ipaddress.IPv4Address("192.168.1.1")
    assert ip_type.convert(val, None, None) is val

def test_ip_address_integration():
    @click.command()
    @click.option("--ip", type=click.IPAddress)
    def cli(ip):
        click.echo(str(ip))

    runner = click.testing.CliRunner()
    result = runner.invoke(cli, ["--ip", "10.0.0.1"])
    assert result.exit_code == 0
    assert result.output.strip() == "10.0.0.1"

def test_ip_address_integration_fail():
    @click.command()
    @click.option("--ip", type=click.IPAddress)
    def cli(ip):
        click.echo(str(ip))

    runner = click.testing.CliRunner()
    result = runner.invoke(cli, ["--ip", "999.999.999.999"])
    assert result.exit_code != 0
    assert "Invalid value" in result.output