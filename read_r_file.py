"""Reads the data files made by the R language (.rds and .rda), without needing R.

R writes a file as a list of items. Each item starts with a number that says what kind it
is. This reads only the kinds these files use, and stops with an error on anything else.
"""
import bz2
import gzip
import lzma
import struct

import numpy as np

SYMBOL, PAIRS, TEXT, INTEGERS, DECIMALS, TEXT_LIST, LIST = 1, 2, 9, 13, 14, 16, 19
LOGICALS = 10
END, SEEN_BEFORE, SPECIAL = 254, 255, (242, 251, 252, 253)


def unpack(path):
    raw = open(path, "rb").read()
    if raw[:2] == b"\x1f\x8b":
        return gzip.decompress(raw)
    if raw[:3] == b"BZh":
        return bz2.decompress(raw)
    if raw[:6] == b"\xfd7zXZ\x00":
        return lzma.decompress(raw)
    return raw


class Reader:
    def __init__(self, data):
        self.data = data
        self.place = 0
        self.symbols = []

    def number(self):
        value = struct.unpack_from(">i", self.data, self.place)[0]
        self.place = self.place + 4
        return value

    def text(self):
        kind = self.number() & 255
        if kind != TEXT:
            raise ValueError("Expected text, found kind " + str(kind))
        length = self.number()
        if length < 0:
            return None
        value = self.data[self.place:self.place + length].decode()
        self.place = self.place + length
        return value

    def number_column(self, amount):
        """IDs are stored as text, like "1095275". Turn a long column of them into numbers.

        This loop runs 21 million times for the promotions file, so it is kept very short.
        """
        data = self.data
        place = self.place
        values = np.empty(amount, dtype=np.int64)
        for row in range(amount):
            length = data[place + 7]
            place = place + 8
            digits = data[place:place + length]
            try:
                values[row] = int(digits)
            except ValueError:
                values[row] = int(float(digits))  # R shortens round numbers: 4.0128e+10
            place = place + length
        self.place = place
        return values

    def text_column(self, amount):
        # Look at the first value to see if this is a column of ID numbers.
        length = struct.unpack_from(">i", self.data, self.place + 4)[0]
        first = self.data[self.place + 8:self.place + 8 + max(length, 0)]
        if amount > 100_000 and first.isdigit():
            return self.number_column(amount)
        values = []
        for row in range(amount):
            values.append(self.text())
        return values

    def item(self):
        flags = self.number()
        kind = flags & 255
        has_extras = bool(flags >> 9 & 1)
        has_name = bool(flags >> 10 & 1)

        if kind == END or kind in SPECIAL:
            return None
        if kind == SEEN_BEFORE:
            return self.symbols[(flags >> 8) - 1]
        if kind == SYMBOL:
            self.symbols.append(self.text())
            return self.symbols[-1]
        if kind == PAIRS:
            pairs = {}
            while kind == PAIRS:
                if has_extras:
                    self.item()
                name = None
                if has_name:
                    name = self.item()
                pairs[name] = self.item()
                flags = self.number()
                kind = flags & 255
                has_extras = bool(flags >> 9 & 1)
                has_name = bool(flags >> 10 & 1)
            return pairs

        if kind not in (TEXT_LIST, INTEGERS, LOGICALS, DECIMALS, LIST):
            raise ValueError("This reader does not know kind " + str(kind))
        amount = self.number()
        if kind == TEXT_LIST:
            value = self.text_column(amount)
        elif kind in (INTEGERS, LOGICALS):
            value = np.frombuffer(self.data, ">i4", amount, self.place).astype(np.int32)
            self.place = self.place + 4 * amount
        elif kind == DECIMALS:
            value = np.frombuffer(self.data, ">f8", amount, self.place).astype(np.float64)
            self.place = self.place + 8 * amount
        else:
            value = []
            for position in range(amount):
                value.append(self.item())

        if has_extras:
            extras = self.item()
            if "names" in extras:
                table = {}
                for position in range(len(value)):
                    table[extras["names"][position]] = value[position]
                return table
            if "levels" in extras:
                # A category column: numbers that point into a list of names.
                return np.array(extras["levels"])[value - 1]
        return value


def read_r_file(path):
    data = unpack(path)
    reader = Reader(data)
    if data[:4] in (b"RDX2", b"RDX3"):
        reader.place = 5
    if data[reader.place:reader.place + 2] != b"X\n":
        raise ValueError("Not an R data file")
    reader.place = reader.place + 2
    version = reader.number()
    reader.place = reader.place + 8
    if version == 3:
        length = reader.number()
        reader.place = reader.place + length
    return reader.item()
