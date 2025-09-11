import pytest
from src.telemetry.bitops import set_bits_le

def test_set_bits_le_out_of_bounds_raises():
    b = bytearray(4)  
    with pytest.raises(ValueError):
        set_bits_le(b, 24, 40, 0xFFFF) 