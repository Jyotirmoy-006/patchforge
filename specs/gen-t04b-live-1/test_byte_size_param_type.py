import pytest
from click.types import ByteSize

def test_byte_size():
    bs = ByteSize()
    assert bs.convert("1KB", None, None) == 1000
    assert bs.convert("2.5MB", None, None) == 2500000
    
    bs_bin = ByteSize(binary=True)
    assert bs_bin.convert("1KiB", None, None) == 1024
    
    with pytest.raises(Exception):
        bs.convert("invalid", None, None)