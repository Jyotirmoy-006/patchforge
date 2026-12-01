import pytest
import click

def test_range_basic_bounds():
    from click.types import Range
    rng = Range(0, 10)
    assert rng.name == "range"
    assert rng(5) == 5
    with pytest.raises(click.BadParameter):
        rng(15)
    with pytest.raises(click.BadParameter):
        rng(-1)

def test_range_open_bounds():
    from click.types import Range
    rng = Range(0, 10, min_open=True, max_open=True)
    assert rng(5) == 5
    with pytest.raises(click.BadParameter):
        rng(0)
    with pytest.raises(click.BadParameter):
        rng(10)

def test_range_step():
    from click.types import Range
    rng = Range(0, 10, step=2)
    assert rng(4) == 4
    with pytest.raises(click.BadParameter):
        rng(3)

def test_range_repr():
    from click.types import Range
    rng = Range(1, 5)
    assert repr(rng) == "<Range 1 5>"
