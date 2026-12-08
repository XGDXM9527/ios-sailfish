#!/usr/bin/env python3
"""Minimal flattened device tree reader for Phase-0 hardware inspection."""
import struct
import sys

BEGIN, END, PROP, NOP, ENDALL = 1, 2, 3, 4, 9


def u32(buf, off):
    return struct.unpack_from('>I', buf, off)[0]


def read_dtb(path):
    data = open(path, 'rb').read()
    magic, totalsize, off_dt, off_str, off_rsv, version = struct.unpack_from('>IIIIII', data, 0)
    assert magic == 0xd00dfeed, 'not a dtb'
    strings = data[off_str:]
    return data, off_dt, strings, version


def cstr(strings, off):
    end = strings.find(b'\0', off)
    return strings[off:end].decode('utf-8', 'replace')


def walk(path, wanted):
    data, off, strings, version = read_dtb(path)
    depth = 0
    stack = []
    while off < len(data):
        tag = u32(data, off)
        off += 4
        if tag == BEGIN:
            name = cstr(data, off)
            off += len(name) + 1
            while off % 4:
                off += 1
            stack.append(name)
            depth += 1
            if any(w.lower() == name.lower() for w in wanted):
                print(f'NODE {"  " * (depth - 1)}{name}')
        elif tag == PROP:
            length, nameoff = u32(data, off), u32(data, off + 4)
            off += 8
            val = data[off:off + length]
            off += (length + 3) & ~3
            name = cstr(strings, nameoff)
            if depth and any(w.lower() == stack[-1].lower() for w in wanted):
                if name in ('reg', 'compatible', 'model', 'device_type', 'qcom,msm-id', 'interrupts', 'clock-frequency'):
                    if name == 'reg':
                        cells = [struct.unpack_from('>I', val, i)[0] for i in range(0, len(val) - 3, 4)]
                        print(f'  {name} = {[hex(x) for x in cells]}')
                    elif name == 'compatible':
                        print(f'  {name} = {val.rstrip(b"\0").decode("utf-8", "replace").split("\0")}')
                    else:
                        print(f'  {name} = {val.rstrip(b"\0").decode("utf-8", "replace")}')
        elif tag == END:
            depth -= 1
            if stack:
                stack.pop()
        elif tag == NOP:
            continue
        elif tag == ENDALL:
            break
        else:
            raise SystemExit(f'bad tag {tag} at {off}')


if __name__ == '__main__':
    if len(sys.argv) < 3:
        raise SystemExit('usage: dtb_dump.py FILE.dtb NODE...')
    walk(sys.argv[1], sys.argv[2:])
