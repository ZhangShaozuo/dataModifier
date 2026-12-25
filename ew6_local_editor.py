#!/usr/bin/env python3
"""Read or edit the local EW6 1.8.8 headquarters save. Python 3, stdlib only."""
import argparse
import hashlib
import struct
from pathlib import Path

MAGIC = b"YSAE\x01\x00\x00\x00"
ITEMS = {212: "Tactical manuscript", 213: "Gold laurel", 214: "Imperial silver"}
ITEM_LIMIT = 999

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

def item_records(corps):
    """Return existing records for these three IDs; do not invent missing records."""
    items = {}
    for k, w, value, _ in fields(corps):
        if (k, w) != (22, 2):
            continue
        item_id = get(value, 1, 0)
        if item_id not in ITEMS:
            continue
        if item_id in items:
            raise ValueError(f"Duplicate item record: {item_id}")
        get(value, 2, 0)
        items[item_id] = value
    return items

def set_item_counts(corps, counts):
    existing = item_records(corps)
    for item_id, count in counts.items():
        if item_id not in ITEMS or not 0 <= count <= ITEM_LIMIT:
            raise ValueError(f"Invalid item ID or balance: {item_id} = {count}")
        if item_id not in existing:
            raise ValueError(f"Item {item_id} ({ITEMS[item_id]}) is not present in this save; "
                             "obtain a valid item record in-game first")
    parts = []
    for k, w, value, raw in fields(corps):
        if (k, w) == (22, 2) and get(value, 1, 0) in counts:
            new_value = replace(value, 2, 0, counts[get(value, 1, 0)])
            parts.append(encode_varint(22 * 8 + 2) + encode_varint(len(new_value)) + new_value)
        else:
            parts.append(raw)
    return b"".join(parts)

def protected_corps_fields(corps, changed_items, change_currency):
    """Omit only explicitly edited balances, retaining item IDs, status, and all other fields."""
    result = []
    for k, w, value, raw in fields(corps):
        if change_currency and (k, w) in ((4, 0), (8, 0)):
            continue
        if (k, w) == (22, 2) and get(value, 1, 0) in changed_items:
            result.append((k, w, tuple(r for ik, iw, _, r in fields(value)
                                       if (ik, iw) != (2, 0))))
        else:
            result.append((k, w, raw))
    return result

def show(corps, prefix=""):
    for name, field in [("Money", 4), ("Medal", 8), ("costMoney", 6), ("costMedal", 7)]:
        print(f"{prefix}{name}: {get(corps, field, 0):,}")
    items = item_records(corps)
    for item_id, name in ITEMS.items():
        value = f"{get(items[item_id], 2, 0):,}" if item_id in items else "not present"
        print(f"{prefix}{name} ({item_id}): {value}")

def edit(data, battles, item_counts=None):
    item_counts = item_counts or {}
    payload = unpack(data)
    corps = get(payload, 1, 2)
    money = get(corps, 4, 0) + battles * 1600
    medal = get(corps, 8, 0) + battles * 40
    if not (0 <= money <= 2147483647 and 0 <= medal <= 2147483647):
        raise ValueError("Balance would exceed a signed 32-bit integer")
    new_corps = replace(replace(corps, 4, 0, money), 8, 0, medal) if battles else corps
    if item_counts:
        new_corps = set_item_counts(new_corps, item_counts)
    result = pack(replace(payload, 1, 2, new_corps))
    check_payload = unpack(result)
    check_corps = get(check_payload, 1, 2)
    if (get(check_corps, 4, 0), get(check_corps, 8, 0)) != (money, medal):
        raise ValueError("Post-write balance verification failed")
    actual_items = item_records(check_corps)
    for item_id, count in item_counts.items():
        if get(actual_items[item_id], 2, 0) != count:
            raise ValueError(f"Post-write item balance verification failed: {item_id}")
    if protected_corps_fields(corps, item_counts, bool(battles)) != protected_corps_fields(
            check_corps, item_counts, bool(battles)):
        raise ValueError("Unexpected player data change")
    if [v for v in fields(payload) if v[0] != 1] != [v for v in fields(check_payload) if v[0] != 1]:
        raise ValueError("Unexpected headquarters data change")
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--battles", type=int, default=0, help="Calculate balance increase of 1600 money and 40 medals per battle")
    parser.add_argument("--manuscript", type=int, help="Set tactical manuscript (212) balance, 0-999")
    parser.add_argument("--laurel", type=int, help="Set gold laurel (213) balance, 0-999")
    parser.add_argument("--silver", type=int, help="Set imperial silver (214) balance, 0-999")
    parser.add_argument("--output", type=Path, help="Write a separate edited local save; never overwrite the source")
    args = parser.parse_args()
    if args.battles < 0:
        parser.error("--battles must be nonnegative")
    item_counts = {k: v for k, v in ((212, args.manuscript), (213, args.laurel),
                                    (214, args.silver)) if v is not None}
    if any(not 0 <= v <= ITEM_LIMIT for v in item_counts.values()):
        parser.error("Item balance must be between 0 and 999")
    data = args.source.read_bytes()
    show(get(unpack(data), 1, 2))
    print("Original checksum: OK")
    if args.battles or args.output or item_counts:
        result = edit(data, args.battles, item_counts)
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
