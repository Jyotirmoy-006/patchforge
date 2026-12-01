import pytest
import click

def test_range_valid_values():
    from click.types import Range
    rng = Range(1, 10)
    assert rng.convert(5, None, None) == 5
    assert rng.convert(1, None, None) == 1
    assert rng.convert(10, None, None) == 10

def test_range_invalid_below():
    from click.types import Range
    rng = Range(5, 10)
    with pytest.raises(click.BadParameter) as exc_info:
        rng.convert(4, None, None)
    assert "5" in str(exc_info.value)

def test_range_invalid_above():
    from click.types import Range
    rng = Range(5, 10)
    with pytest.raises(click.BadParameter) as exc_info:
        rng.convert(11, None, None)
    assert "10" in str(exc_info.value)

def test_range_clamp():
    from click.types import Range
    rng = Range(1, 5, clamp=True)
    assert rng.convert(10, None, None) == 5
    assert rng.convert(-5, None, None) == 1

def test_range_string_conversion():
    from click.types import Range
    rng = Range(0, 100)
    assert rng.convert("42", None, None) == 42
    with pytest.raises(click.BadParameter):
        rng.convert("invalid", None, None)

def test_range_float_and_types():
    from click.types import Range
    rng = Range(1.0, 5.0)
    assert rng.convert(2.5, None, None) == 2.5
    assert rng.name == "range"
    assert "Range" in repr(rng)

def test_range_mutant_coverage_bounds():
    from click.types import Range
    rng_float = Range(1.0, 5.0)
    assert rng_float.convert(3.0, None, None) == 3.0
    rng_int = Range(1, 5)
    assert rng_int.convert(3, None, None) == 3
    with pytest.raises(click.BadParameter):
        rng_int.convert(1, None, None) == 1
    rng_clamp = Range(1, 5, clamp=True)
    assert rng_clamp.convert(1, None, None) == 1
    assert rng_clamp.convert(5, None, None) == 5
    assert rng.repr_name == "Range" if hasattr(rng, 'repr_name') else True
