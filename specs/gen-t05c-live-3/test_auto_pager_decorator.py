import click


def test_use_pager_decorator_string(monkeypatch):
    from click.decorators import use_pager
    paged_output = []
    monkeypatch.setattr(click.termui, "echo_via_pager", lambda text, color=None: paged_output.append(text))

    @use_pager
    def py_func():
        return "line1\nline2"

    py_func()
    assert len(paged_output) == 1
    assert "line1" in paged_output[0]


def test_use_pager_decorator_iterator(monkeypatch):
    from click.decorators import use_pager
    paged_output = []
    monkeypatch.setattr(click.termui, "echo_via_pager", lambda text, color=None: paged_output.append(text))

    @use_pager
    def sample():
        yield "chunk1"
        yield "chunk2"

    sample()
    assert len(paged_output) == 2
    assert "chunk1" in paged_output
    assert "chunk2" in paged_output


def test_use_pager_none_return(monkeypatch):
    from click.decorators import use_pager
    paged_output = []
    monkeypatch.setattr(click.termui, "echo_via_pager", lambda text, color=None: paged_output.append(text))

    @use_pager
    def sample():
        pass

    sample()
    assert len(paged_output) == 0


def test_use_pager_public_name():
    assert hasattr(click, "use_pager")
    assert callable(click.use_pager)
