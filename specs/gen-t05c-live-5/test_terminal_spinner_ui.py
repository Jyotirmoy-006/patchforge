import sys
import io

def test_spinner_basic():
    import click
    stream = io.StringIO()
    with click.Spinner(label="Loading", file=stream, frames=("A", "B")) as s:
        assert s.label == "Loading"
        assert not s.finished
    assert s.finished

def test_spinner_function():
    import click
    stream = io.StringIO()
    with click.spinner(label="Processing", file=stream):
        pass

def test_spinner_non_tty():
    import click
    stream = io.StringIO()
    with click.Spinner(label="Test", file=stream) as s:
        assert s.is_hidden
