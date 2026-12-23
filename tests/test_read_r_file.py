import gzip
import struct

import pytest

from read_r_file import read_r_file


def number(value):
    return struct.pack(">i", value)


def text(value):
    if value is None:
        return number(9) + number(-1)
    return number(9) + number(len(value)) + value.encode()


def text_list(values, flags=16):
    parts = number(flags) + number(len(values))
    for value in values:
        parts = parts + text(value)
    return parts


def small_table():
    """The bytes R would write for a table with a text, a number and a category column."""
    has_extras = 1 << 9
    named_pair = number(2 | 1 << 10)
    end = number(254)
    decimals = number(14) + number(2) + struct.pack(">dd", 1.5, -2.0)
    category = (number(13 | has_extras) + number(2) + number(2) + number(1)
                + named_pair + number(1) + text("levels") + text_list(["low", "high"]) + end)
    return (b"X\n" + number(2) + number(0) + number(0)
            + number(19 | has_extras) + number(3)
            + text_list(["milk", None]) + decimals + category
            + named_pair + number(1) + text("names") + text_list(["name", "amount", "level"]) + end)


def test_reads_a_table(tmp_path):
    path = tmp_path / "small.rds"
    path.write_bytes(gzip.compress(small_table()))
    table = read_r_file(path)
    assert table["name"] == ["milk", None]
    assert list(table["amount"]) == [1.5, -2.0]
    assert list(table["level"]) == ["high", "low"]


def test_refuses_other_files(tmp_path):
    path = tmp_path / "wrong.rds"
    path.write_bytes(b"hello, I am not from R")
    with pytest.raises(ValueError):
        read_r_file(path)
