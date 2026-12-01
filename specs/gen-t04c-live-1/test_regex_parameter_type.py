import re
import pytest
import click
from click.testing import CliRunner

def test_regex_param_type_valid_option():
    @click.command()
    @click.option("--serial", type=click.RegexParamType(r"[A-Z]{2}-\d{4}"))
    def cli(serial):
        click.echo(serial)

    runner = CliRunner()
    result = runner.invoke(cli, ["--serial", "AB-1234"])
    assert result.exit_code == 0
    assert result.output == "AB-1234\n"

def test_regex_param_type_invalid_default_error():
    param_type = click.RegexParamType(r"\d{4}")
    with pytest.raises(click.BadParameter) as exc_info:
        param_type.convert("1234abc", None, None)
    assert "'1234abc'" in exc_info.value.message
    assert "'\\d{4}'" in exc_info.value.message

def test_regex_param_type_custom_error_message():
    formatted_type = click.RegexParamType(
        r"ID-\d+",
        error_message="{value} is invalid for {pattern}",
    )
    with pytest.raises(click.BadParameter, match=r"bad is invalid for ID-\\d\+"):
        formatted_type.convert("bad", None, None)

def test_regex_param_type_compiled_pattern_flags_and_search():
    compiled = re.compile(r"^abc-\d+$")
    assert click.RegexParamType(compiled).convert("abc-42", None, None) == "abc-42"
    icase_type = click.RegexParamType(r"abc", flags=re.IGNORECASE)
    assert icase_type.convert("ABC", None, None) == "ABC"
    search_type = click.RegexParamType(r"\d{3}", fullmatch=False)
    assert search_type.convert("item-123-ok", None, None) == "item-123-ok"

def test_regex_param_type_argument_and_metadata():
    param_type = click.RegexParamType(r"\d+")
    assert param_type.convert(42, None, None) == "42"
    assert repr(param_type) == "RegexParamType('\\d+')"
    info = param_type.to_info_dict()
    assert info["pattern"] == r"\d+"
