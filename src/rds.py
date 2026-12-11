"""Minimal reader for R .rds files (XDR serialization, versions 2 and 3).

Handles what data frames of plain columns need: logical, integer, double and
character vectors, lists, pairlists (attributes), symbols, factors (as codes
plus a levels attribute) and references. Enough for the worldfootballR
Understat shot archives; not a general R deserializer.

    from rds import read_data_frame
    cols = read_data_frame("epl_shot_data.rds")   # {name: list}
"""
import bz2
import gzip
import lzma
import struct

NILVALUE, REFSXP, GLOBALENV, UNBOUNDVALUE, MISSINGARG, BASENAMESPACE = 254, 255, 253, 252, 251, 247
EMPTYENV, BASEENV, ALTREP = 242, 241, 238
SYMSXP, LISTSXP, LANGSXP, CHARSXP, LGLSXP, INTSXP, REALSXP, STRSXP, VECSXP = 1, 2, 6, 9, 10, 13, 14, 16, 19
NA_INT = -2**31


class RObj:
    def __init__(self, value, attrs=None):
        self.value, self.attrs = value, attrs or {}


class _Reader:
    def __init__(self, buf):
        self.b, self.i, self.refs = buf, 0, []

    def int(self):
        (v,) = struct.unpack_from(">i", self.b, self.i)
        self.i += 4
        return v

    def length(self):
        n = self.int()
        if n == -1:
            hi, lo = self.int(), self.int()
            n = (hi << 32) + lo
        return n

    def item(self):
        flags = self.int()
        t, has_attr, has_tag = flags & 0xFF, flags & (1 << 9), flags & (1 << 10)
        if t in (NILVALUE, GLOBALENV, UNBOUNDVALUE, MISSINGARG, BASENAMESPACE, EMPTYENV, BASEENV):
            return None
        if t == REFSXP:
            idx = flags >> 8 or self.int()
            return self.refs[idx - 1]
        if t == SYMSXP:
            name = self.item()
            self.refs.append(name)
            return name
        if t == CHARSXP:
            n = self.int()
            if n == -1:
                return None
            latin1 = (flags >> 12) & 4  # LATIN1_MASK in the CHARSXP's gp bits
            s = self.b[self.i:self.i + n].decode("latin-1" if latin1 else "utf-8", "replace")
            self.i += n
            return s
        if t in (LISTSXP, LANGSXP):
            out = {}
            while True:
                attrs = self.attrs() if has_attr else None
                tag = self.item() if has_tag else None
                out[tag if tag is not None else len(out)] = self.item()
                flags = self.int()
                t, has_attr, has_tag = flags & 0xFF, flags & (1 << 9), flags & (1 << 10)
                if t != LISTSXP:
                    if t != NILVALUE:
                        raise ValueError(f"unexpected pairlist tail type {t}")
                    return out
        if t in (LGLSXP, INTSXP):
            n = self.length()
            v = list(struct.unpack_from(f">{n}i", self.b, self.i))
            self.i += 4 * n
            v = [None if x == NA_INT else x for x in v]
            if t == LGLSXP:
                v = [None if x is None else bool(x) for x in v]
        elif t == REALSXP:
            n = self.length()
            v = list(struct.unpack_from(f">{n}d", self.b, self.i))
            self.i += 8 * n
        elif t == STRSXP:
            v = [self.item() for _ in range(self.length())]
        elif t == VECSXP:
            v = [self.item() for _ in range(self.length())]
        else:
            raise ValueError(f"unsupported SEXP type {t} at byte {self.i - 4}")
        return RObj(v, self.attrs()) if has_attr else v

    def attrs(self):
        pl = self.item()
        return pl if isinstance(pl, dict) else {}


def read_rds(path):
    raw = open(path, "rb").read()
    for decompress in (gzip.decompress, bz2.decompress, lzma.decompress):
        try:
            raw = decompress(raw)
            break
        except Exception:
            pass
    if raw[:2] != b"X\n":
        raise ValueError("only XDR-format .rds files are supported")
    r = _Reader(raw)
    r.i = 2
    version = r.int()
    r.int(), r.int()  # writer R version, minimal reader version
    if version == 3:
        r.i += r.int()  # native encoding string
    return r.item()


def read_data_frame(path):
    obj = read_rds(path)
    names = obj.attrs["names"]
    names = names.value if isinstance(names, RObj) else names
    cols = {}
    for name, col in zip(names, obj.value):
        if isinstance(col, RObj) and "levels" in col.attrs:
            levels = col.attrs["levels"]
            levels = levels.value if isinstance(levels, RObj) else levels
            col = [None if c is None else levels[c - 1] for c in col.value]
        elif isinstance(col, RObj):
            col = col.value
        cols[name] = col
    return cols
