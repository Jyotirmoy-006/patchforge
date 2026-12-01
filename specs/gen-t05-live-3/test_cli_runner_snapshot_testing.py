import pytest
import os
from click.testing import CliRunner
import click
import difflib

@click.command()
def hello():
    click.echo("Hello World!")

def test_assert_snapshot_creates_file(tmp_path):
    runner = CliRunner()
    result = runner.invoke(hello)
    snapshot = tmp_path / "snapshot.txt"
    runner.assert_snapshot(result, snapshot)
    assert snapshot.exists()
    assert snapshot.read_text() == "Hello World!\n"

def test_assert_snapshot_matches(tmp_path):
    runner = CliRunner()
    result = runner.invoke(hello)
    snapshot = tmp_path / "snapshot.txt"
    snapshot.write_text("Hello World!\n")
    runner.assert_snapshot(result, snapshot)

def test_assert_snapshot_mismatch(tmp_path):
    runner = CliRunner()
    result = runner.invoke(hello)
    snapshot = tmp_path / "snapshot.txt"
    snapshot.write_text("Goodbye!\n")
    with pytest.raises(AssertionError) as excinfo:
        runner.assert_snapshot(result, snapshot)
    msg = str(excinfo.value)
    assert "Snapshot mismatch" in msg
    # Verify the diagnostic message contains the exact labels used in the implementation
    assert "expected" in msg
    assert "actual" in msg
    # Ensure the diff is present
    assert "- Goodbye!" in msg
    assert "+ Hello World!" in msg

def test_assert_snapshot_handles_bytes(tmp_path):
    @click.command()
    def binary():
        click.echo("\xff")
    runner = CliRunner()
    result = runner.invoke(binary)
    snapshot = tmp_path / "bin.txt"
    runner.assert_snapshot(result, snapshot)
    assert snapshot.read_text() == "\xff\n"

def test_assert_snapshot_no_output(tmp_path):
    @click.command()
    def empty():
        pass
    runner = CliRunner()
    result = runner.invoke(empty)
    snapshot = tmp_path / "empty.txt"
    runner.assert_snapshot(result, snapshot)
    assert snapshot.read_text() == ""