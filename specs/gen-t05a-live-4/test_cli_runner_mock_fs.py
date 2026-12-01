import pytest

def test_mock_file_system_basic() -> None:
    from click.testing import MockFileSystem
    mfs = MockFileSystem({"foo.txt": "content"})
    with mfs as fs:
        assert "foo.txt" in fs.files
        assert fs.files["foo.txt"] == "content"

def test_mock_file_system_empty() -> None:
    from click.testing import MockFileSystem
    mfs = MockFileSystem()
    with mfs as fs:
        assert fs.files == {}

def test_mock_file_system_runner_integration() -> None:
    from click.testing import CliRunner, MockFileSystem
    runner = CliRunner()
    mfs = MockFileSystem({"test.txt": "hello"})
    with mfs as fs:
        assert fs.files["test.txt"] == "hello"
