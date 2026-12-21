#!/usr/bin/env python3
"""Read or edit the local EW6 1.8.8 headquarters save. Python 3, stdlib only."""
import argparse
import hashlib
import struct
from pathlib import Path

MAGIC = b"YSAE\x01\x00\x00\x00"

def varint(buf, start):
    value = 0
    for shift in range(0, 70, 7):
        if start >= len(buf):
            raise ValueError("Truncated varint")
        byte = buf[start]
        start += 1
        value |= (byte & 127) << shift
        if byte < 128:
            return value, start
    raise ValueError("Invalid varint")

def encode_varint(value):
    if value < 0:
        raise ValueError("Negative value")
    out = bytearray()
    while value >= 128:
        out.append((value & 127) | 128)
        value >>= 7
    out.append(value)
    return bytes(out)

def fields(buf):
    pos = 0
    while pos < len(buf):
        start = pos
        key, pos = varint(buf, pos)
        field, wire = key >> 3, key & 7
        if not field:
            raise ValueError("Invalid field number")
        if wire == 0:
            value, pos = varint(buf, pos)
        elif wire == 2:
            n, pos = varint(buf, pos)
            value = buf[pos:pos+n]
            pos += n
        elif wire in (1, 5):
            n = 8 if wire == 1 else 4
            value = buf[pos:pos+n]
            pos += n
        else:
            raise ValueError("Unsupported wire type")
        if pos > len(buf):
            raise ValueError("Truncated field")
        yield field, wire, value, buf[start:pos]

def get(buf, field, wire):
    found = [v for k, w, v, _ in fields(buf) if k == field and w == wire]
    if len(found) != 1:
        raise ValueError(f"Expected exactly one field {field}")
    return found[0]

def replace(buf, field, wire, value):
    get(buf, field, wire)
    encoded = encode_varint(field * 8 + wire)
    if wire == 0:
        encoded += encode_varint(value)
    elif wire == 2:
        encoded += encode_varint(len(value)) + value
    else:
        raise ValueError("Unsupported replacement")
    return b"".join(encoded if (k, w) == (field, wire) else raw
                    for k, w, _, raw in fields(buf))

def digest(payload):
    return hashlib.md5(payload + b"ew6android").digest()

def unpack(data):
    if len(data) < 28 or data[:8] != MAGIC:
        raise ValueError("Unsupported headquarters save header")
    payload = data[28:]
    if struct.unpack_from("<I", data, 8)[0] != len(payload):
        raise ValueError("Save length check failed")
    if digest(payload) != data[12:28]:
        raise ValueError("Save checksum failed; refusing to edit")
    return payload

def pack(payload):
    return MAGIC + struct.pack("<I", len(payload)) + digest(payload) + payload

def show(corps, prefix=""):
    for name, field in [("Money", 4), ("Medal", 8), ("costMoney", 6), ("costMedal", 7)]:
        print(f"{prefix}{name}: {get(corps, field, 0):,}")

def edit(data, battles):
    payload = unpack(data)
    corps = get(payload, 1, 2)
    money = get(corps, 4, 0) + battles * 1600
    medal = get(corps, 8, 0) + battles * 40
    if not (0 <= money <= 2147483647 and 0 <= medal <= 2147483647):
        raise ValueError("Balance would exceed a signed 32-bit integer")
    new_corps = replace(replace(corps, 4, 0, money), 8, 0, medal)
    result = pack(replace(payload, 1, 2, new_corps))
    check_payload = unpack(result)
    check_corps = get(check_payload, 1, 2)
    if (get(check_corps, 4, 0), get(check_corps, 8, 0)) != (money, medal):
        raise ValueError("Post-write balance verification failed")
    if [v for v in fields(corps) if v[0] not in (4, 8)] != [v for v in fields(check_corps) if v[0] not in (4, 8)]:
        raise ValueError("Unexpected player data change")
    if [v for v in fields(payload) if v[0] != 1] != [v for v in fields(check_payload) if v[0] != 1]:
        raise ValueError("Unexpected headquarters data change")
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--battles", type=int, default=0, help="Calculate balance increase of 1600 money and 40 medals per battle")
    parser.add_argument("--output", type=Path, help="Write a separate edited local save; never overwrite the source")
    args = parser.parse_args()
    if args.battles < 0:
        parser.error("--battles must be nonnegative")
    data = args.source.read_bytes()
    show(get(unpack(data), 1, 2))
    print("Original checksum: OK")
    if args.battles or args.output:
        result = edit(data, args.battles)
        print("\nCalculated new values:")
        show(get(unpack(result), 1, 2))
        print("Output checksum and unchanged fields: OK")
        if args.output:
            if args.output.resolve() == args.source.resolve():
                parser.error("Output must differ from source")
            with args.output.open("xb") as f:
                f.write(result)
            print(f"Saved: {args.output}")
        else:
            print("Preview only; no file written.")

if __name__ == "__main__":
    main()
