import click
from click.testing import CliRunner

def test_use_pager_decorator_string(monkeypatch):
    from click.decorators import use_pager
    paged_output = []
    monkeypatch.setattr(click.termui, "echo_via_pager", lambda text, color=None: paged_output.append(text))

    @use_pager
    def py_func():
        return "line1\nline2"

    result = py_func()
    assert len(paged_output) == 1
    assert "line1" in paged_output[0]
    assert result == "line1\nline2"

def test_use_pager_decorator_iterator(monkeypatch):
    from click.decorators import use_pager
    paged_output = []
    monkeypatch.setattr(click.termui, "echo_via_pager", lambda text, color=None: paged_output.append(text))

    @use_pager
    def sample():
        yield "chunk1"
        yield "chunk2"

    sample()
    assert len(paged_output) == 1

def test_use_pager_none_return(monkeypatch):
    from click.decorators import use_pager
    paged_output = []
    monkeypatch.setattr(click.termui, "echo_via_pager", lambda text, color=None: paged_output.append(text))

    @use_pager
    def sample():
        pass

    result = sample()
    assert len(paged_output) == 0
    assert result is None

def test_use_pager_public_name():
    assert hasattr(click, "use_pager")
    assert callable(click.use_pager)

def test_auto_pager_decorator_cli(monkeypatch):
    paged_output = []
    monkeypatch.setattr(click.termui, "echo_via_pager", lambda text, color=None: paged_output.append(text))
    
    @click.command()
    @click.use_pager
    def cli():
        return "cli_output"

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 0
    assert len(paged_output) == 1
    assert paged_output[0] == "cli_output"
    assert result.output == ""

def test_auto_pager_decorator_iterator_cli(monkeypatch):
    paged_output = []
    monkeypatch.setattr(click.termui, "echo_via_pager", lambda text, color=None: paged_output.append(text))

    @click.command()
    @click.use_pager
    def cli():
        yield "chunk1"
        yield "chunk2"

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 0
    assert len(paged_output) == 1
    assert list(paged_output[0]) == ["chunk1", "chunk2"]

def test_use_pager_preserves_metadata():
    def original():
        """Original docstring."""
        return "ok"

    decorated = click.use_pager(original)
    assert decorated.__name__ == "original"
    assert decorated.__doc__ == "Original docstring."
    assert decorated.__wrapped__ is original