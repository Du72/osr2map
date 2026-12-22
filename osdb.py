"""Write a CollectionManager .osdb file (full "o!dm8" format)."""
import gzip
import struct
import time


def _text(s):
    """.NET BinaryWriter string: ULEB128 byte length, then UTF-8."""
    raw = s.encode("utf-8")
    n, size = len(raw), bytearray()
    while n >= 0x80:
        size.append(n & 0x7F | 0x80)
        n >>= 7
    size.append(n)
    return bytes(size) + raw


def _int(n):
    return struct.pack("<i", n)


def write_osdb(path, collection, maps):
    """maps: dicts with "md5", plus "map_id" and the other details if the API knew the map."""
    known = [m for m in maps if "map_id" in m]
    unknown = [m["md5"] for m in maps if "map_id" not in m]
    saved = time.time() / 86400 + 25569  # date as an OLE automation number

    body = [_text("o!dm8"), struct.pack("<d", saved), _text("osr2map"), _int(1),
            _text(collection), _int(-1), _int(len(known))]  # -1: no online ID
    for m in known:
        body += [_int(m["map_id"]), _int(m["set_id"]),
                 _text(m["artist"]), _text(m["title"]), _text(m["diff"]),
                 _text(m["md5"]), _text(""),  # empty user comment
                 struct.pack("<Bd", m["mode"], m["stars"])]
    body += [_int(len(unknown))] + [_text(h) for h in unknown]
    body.append(_text("By Piotrekol"))  # footer CollectionManager checks for

    with open(path, "wb") as f:
        f.write(_text("o!dm8") + gzip.compress(b"".join(body)))
