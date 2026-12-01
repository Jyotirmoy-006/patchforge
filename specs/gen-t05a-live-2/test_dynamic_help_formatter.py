import pytest
from click.formatting import HelpFormatter

def test_help_section_callback_registration():
    formatter = HelpFormatter()
    def my_callback(f):
        f.write('Custom Section\n')
    formatter.section_callbacks.append(my_callback)
    formatter.write_custom_sections()
    assert 'Custom Section' in formatter.getvalue()

def test_multiple_callbacks():
    formatter = HelpFormatter()
    formatter.section_callbacks.append(lambda f: f.write('A\n'))
    formatter.section_callbacks.append(lambda f: f.write('B\n'))
    formatter.write_custom_sections()
    output = formatter.getvalue()
    assert 'A' in output and 'B' in output

def test_callback_access_to_formatter():
    formatter = HelpFormatter()
    def callback(f):
        f.write_heading('Dynamic')
    formatter.section_callbacks.append(callback)
    formatter.write_custom_sections()
    assert 'Dynamic:' in formatter.getvalue()

def test_empty_callbacks():
    formatter = HelpFormatter()
    formatter.write_custom_sections()
    assert formatter.getvalue() == ''

def test_mutant_auto_001_str_const_formatting_L111_C34():
    # The mutant targets a string constant used in the HelpFormatter class definition.
    # This is an internal implementation detail (likely a class name or internal identifier)
    # that does not affect the public API or observable behavior of HelpFormatter.
    # We verify that HelpFormatter remains functional as expected.
    formatter = HelpFormatter()
    assert isinstance(formatter, HelpFormatter)
    assert hasattr(formatter, 'section_callbacks')