"""Convert rcarbon's emedyd.rda (an R data file) to CSV without needing R.

emedyd = radiocarbon dates from the eastern Mediterranean spanning the Younger
Dryas (Roberts et al. 2018, Quaternary Science Reviews 184:47-67).

A small reader for R's XDR serialization format: enough for a data frame of
numeric, integer, character and factor columns. Only parses data; runs nothing.

Run:  python -I scripts/convert_emedyd.py
"""
import bz2
import csv
import gzip
import lzma
import math
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "raw" / "HU27_east_mediterranean_yd_dates" / "emedyd.rda"
OUT = SRC.with_name("emedyd_converted.csv")
NA_INT = -2147483648


def decompress(raw):
    if raw[:2] == b"\x1f\x8b":
        return gzip.decompress(raw)
    if raw[:3] == b"BZh":
        return bz2.decompress(raw)
    if raw[:6] == b"\xfd7zXZ\x00":
        return lzma.decompress(raw)
    return raw


class Reader:
    def __init__(self, data):
        self.b, self.i, self.refs = data, 0, []

    def take(self, n):
        out = self.b[self.i:self.i + n]
        self.i += n
        return out

    def int(self):
        return struct.unpack(">i", self.take(4))[0]

    def length(self):
        n = self.int()
        if n == -1:  # long vector
            hi, lo = struct.unpack(">II", self.take(8))
            n = (hi << 32) | lo
        return n

    def item(self):
        flags = self.int()
        typ, has_attr, has_tag = flags & 0xFF, bool(flags & 0x200), bool(flags & 0x400)
        if typ in (254, 253, 252, 251, 242, 241):  # NULL and friends
            return None
        if typ == 255:  # reference to an earlier symbol
            idx = flags >> 8 or self.int()
            return self.refs[idx - 1]
        if typ == 1:  # symbol
            name = self.item()
            self.refs.append(name)
            return name
        if typ in (2, 6):  # pairlist / language: returned as list of (tag, value)
            out = []
            while True:
                if has_attr:
                    self.item()
                tag = self.item() if has_tag else None
                out.append((tag, self.item()))
                flags = self.int()
                typ, has_attr, has_tag = flags & 0xFF, bool(flags & 0x200), bool(flags & 0x400)
                if typ == 254:
                    return out
                if typ not in (2, 6):
                    raise ValueError(f"unexpected pairlist tail type {typ}")
        if typ == 9:  # one string
            n = self.int()
            return None if n == -1 else self.take(n).decode("utf-8", "replace")
        if typ == 238:  # ALTREP: (info, state, attributes)
            info, state, attr = self.item(), self.item(), self.item()
            cls = info[0][1] if info else ""
            if cls == "compact_intseq" and isinstance(state, dict):
                n, start, step = (int(x) for x in state["values"])
                return {"values": [start + k * step for k in range(n)], "attr": {}}
            if cls == "wrap_integer" or cls == "wrap_real" or cls == "wrap_string":
                inner = state["values"][0] if isinstance(state, dict) else state
                return inner
            raise ValueError(f"unsupported ALTREP class {cls}")
        if typ in (10, 13):
            n = self.length()
            vals = list(struct.unpack(f">{n}i", self.take(4 * n)))
            vals = [None if v == NA_INT else v for v in vals]
        elif typ == 14:
            n = self.length()
            vals = [None if math.isnan(v) else v for v in struct.unpack(f">{n}d", self.take(8 * n))]
        elif typ == 16 or typ == 19:
            n = self.length()
            vals = [self.item() for _ in range(n)]
        else:
            raise ValueError(f"unsupported R type {typ} at byte {self.i}")
        attr = dict(self.item() or []) if has_attr else {}
        return {"values": vals, "attr": attr}


def plain(col):
    vals, attr = col["values"], col["attr"]
    levels = attr.get("levels")
    if levels:
        lv = levels["values"]
        return [None if v is None else lv[v - 1] for v in vals]
    return [int(v) if isinstance(v, float) and v.is_integer() else v for v in vals]


def main():
    data = decompress(SRC.read_bytes())
    if data[:3] != b"RDX":
        raise SystemExit("not an R data file")
    r = Reader(data[5:])
    if r.take(2) != b"X\n":
        raise SystemExit("not XDR-format serialization")
    version = r.int()
    r.int(); r.int()
    if version >= 3:
        r.take(r.int())
    objects = r.item()
    name, frame = objects[0]
    names = frame["attr"]["names"]["values"]
    cols = [plain(c) for c in frame["values"]]
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(names)
        for row in zip(*cols):
            w.writerow(["" if v is None else v for v in row])
    print(f"{name}: {len(cols[0])} rows x {len(names)} columns -> {OUT.name}")
    print("columns:", names)


if __name__ == "__main__":
    main()
