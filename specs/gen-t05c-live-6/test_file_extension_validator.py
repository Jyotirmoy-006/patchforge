import os
import pytest
import click

def test_file_extension_valid(tmp_path):
    from click.types import FileExtension
    fe = FileExtension(["txt", "pdf"])
    p = tmp_path / "document.txt"
    p.write_text("hello")
    res = fe.convert(p, None, None)
    assert res == str(p)

def test_file_extension_invalid(tmp_path):
    from click.types import FileExtension
    fe = FileExtension(["txt", ".pdf"])
    p = tmp_path / "document.exe"
    p.write_text("bad")
    with pytest.raises(click.BadParameter) as excinfo:
        fe.convert(str(p), None, None)
    assert "does not have an allowed extension" in str(excinfo.value)

def test_file_extension_case_insensitive():
    from click.types import FileExtension
    fe = FileExtension(["TXT"], case_sensitive=False)
    res = fe.convert("archive.txt", None, None)
    assert res == "archive.txt"

def test_file_extension_case_sensitive():
    from click.types import FileExtension
    fe = FileExtension(["TXT"], case_sensitive=True)
    with pytest.raises(click.BadParameter):
        fe.convert("archive.txt", None, None)
    res = fe.convert("archive.TXT", None, None)
    assert res == "archive.TXT"

def test_file_extension_repr():
    from click.types import FileExtension
    fe = FileExtension(["txt", "pdf"])
    r = repr(fe)
    assert "FileExtension" in r
    assert "txt" in r

def test_file_extension_name_and_mutants():
    from click.types import FileExtension
    fe = FileExtension(["txt"])
    assert fe.name == "file extension"
    assert fe.convert("test.txt", None, None) == "test.txt"
    with pytest.raises(click.BadParameter):
        fe.convert("test.txt.bak", None, None)
    with pytest.raises(click.BadParameter):
        fe.convert("txt", None, None)
    fe_cs = FileExtension(["txt"], case_sensitive=True)
    assert fe_cs.case_sensitive is True
    fe_ci = FileExtension(["txt"], case_sensitive=False)
    assert fe_ci.case_sensitive is False

def test_file_extension_integration_with_command(tmp_path):
    import click
    from click.types import FileExtension

    @click.command()
    @click.option("--file", type=FileExtension(["csv"]))
    def cli(file):
        click.echo(file)

    runner = click.testing.CliRunner()
    valid_file = tmp_path / "data.csv"
    valid_file.write_text("a,b\n1,2")
    result = runner.invoke(cli, ["--file", str(valid_file)])
    assert result.exit_code == 0
    assert str(valid_file) in result.output

    invalid_file = tmp_path / "data.txt"
    invalid_file.write_text("hello")
    result2 = runner.invoke(cli, ["--file", str(invalid_file)])
    assert result2.exit_code != 0
    assert "does not have an allowed extension" in result2.output
