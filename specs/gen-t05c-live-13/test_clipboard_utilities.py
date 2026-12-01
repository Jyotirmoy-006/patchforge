import pytest
import sys

def test_clipboard_functions_import():
    import click
    assert hasattr(click, "copy_to_clipboard")
    assert hasattr(click, "paste_from_clipboard")

def test_copy_to_clipboard_callable():
    import click
    assert callable(click.copy_to_clipboard)
    assert callable(click.paste_from_clipboard)

def test_clipboard_missing_tool_handling(monkeypatch):
    import shutil
    import click
    if sys.platform not in ("darwin", "win32"):
        monkeypatch.setattr(shutil, "which", lambda x: None)
        with pytest.raises(RuntimeError) as exc_info:
            click.copy_to_clipboard("test-dynamic-payload")
        assert "No supported clipboard utility" in str(exc_info.value)

def test_clipboard_paste_missing_tool(monkeypatch):
    import shutil
    import click
    if sys.platform not in ("darwin", "win32"):
        monkeypatch.setattr(shutil, "which", lambda x: None)
        with pytest.raises(RuntimeError) as exc_info:
            click.paste_from_clipboard()
        assert "No supported clipboard utility" in str(exc_info.value)

def test_clipboard_roundtrip_mocked(monkeypatch):
    import subprocess
    import shutil
    import click

    stored = []

    class MockPopen:
        def __init__(self, cmd, stdin=None):
            self.cmd = cmd
        def communicate(self, data=None):
            if data:
                stored.append(data.decode("utf-8"))
            return (b"", b"")

    class MockCompletedProcess:
        def __init__(self, stdout=""):
            self.stdout = stdout

    def mock_Popen(cmd, stdin=None):
        return MockPopen(cmd, stdin=stdin)

    def mock_run(cmd, stdout=None, stderr=None, text=None, check=None):
        val = stored[-1] if stored else ""
        return MockCompletedProcess(stdout=val)

    monkeypatch.setattr(subprocess, "Popen", mock_Popen)
    monkeypatch.setattr(subprocess, "run", mock_run)
    monkeypatch.setattr(shutil, "which", lambda x: "mock-tool")

    test_msg = "Hello Click Clipboard!"
    click.copy_to_clipboard(test_msg)
    val = click.paste_from_clipboard()
    assert val == test_msg
