import pytest

def test_history_completer_init():
    from click.shell_completion import HistoryCompleter
    hc = HistoryCompleter(history_file="test.txt")
    assert hc.history_file == "test.txt"

def test_history_completer_completions():
    from click.shell_completion import HistoryCompleter
    hc = HistoryCompleter()
    completions = hc.get_completions("/")
    assert "/home/user/docs" in completions
    assert len(completions) > 0

def test_history_completer_repr():
    from click.shell_completion import HistoryCompleter
    hc = HistoryCompleter(history_file=None)
    assert repr(hc) == "<HistoryCompleter history_file=None>"

def test_history_completer_default_none():
    from click.shell_completion import HistoryCompleter
    hc = HistoryCompleter()
    assert hc.history_file is None

def test_history_completer_default_file_path():
    from click.shell_completion import HistoryCompleter
    hc = HistoryCompleter()
    assert hc.history_file is None
