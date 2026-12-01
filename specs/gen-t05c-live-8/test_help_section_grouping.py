import click
import pytest

def test_help_section_basic_grouping():
    from click.formatting import HelpFormatter, HelpSection
    formatter = HelpFormatter()
    with formatter.section("Advanced Options"):
        formatter.write_dl([("--extra-opt", "An extra option for advanced users.")])
    res = formatter.getvalue()
    assert "Advanced Options:" in res
    assert "--extra-opt" in res
    assert "An extra option" in res

def test_help_section_repr_and_attributes():
    from click.formatting import HelpFormatter, HelpSection
    formatter = HelpFormatter()
    section = HelpSection(formatter, "Database Configuration")
    assert section.name == "Database Configuration"
    assert section.formatter is formatter
    assert repr(section) == "<HelpSection 'Database Configuration'>"

def test_help_section_invalid_name():
    from click.formatting import HelpFormatter, HelpSection
    formatter = HelpFormatter()
    with pytest.raises(ValueError, match="Section name must be a non-empty string"):
        HelpSection(formatter, "")

def test_help_section_nested_grouping():
    from click.formatting import HelpFormatter, HelpSection
    formatter = HelpFormatter()
    with formatter.section("Main Section"):
        with formatter.section("Sub Group"):
            formatter.write_text("Nested description content here.")
    res = formatter.getvalue()
    assert "Main Section:" in res
    assert "Sub Group:" in res
    assert "Nested description content here."
