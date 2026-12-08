#!/usr/bin/env python3
"""Minimal Android boot.img v2 packer for the shim build (no AOSP tools needed)."""
import argparse
import hashlib
import os
import struct

PAGE = 4096
MAGIC = b'ANDROID!'


def pad(data, page=PAGE):
    return data + b'\0' * ((page - len(data) % page) % page)


def parse_version(v):
    major, minor, patch = (int(x) for x in v.split('.'))
    return (major << 25) | (minor << 18) | (patch << 11)


def parse_patch(v):
    year, month = (int(x) for x in v.split('-'))
    return ((year - 2000) << 4) | month


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--header_version', type=int, default=2)
    ap.add_argument('--kernel', required=True)
    ap.add_argument('--ramdisk', required=True)
    ap.add_argument('--second')
    ap.add_argument('--dtb')
    ap.add_argument('--base', type=lambda x: int(x, 0), default=0)
    ap.add_argument('--kernel_offset', type=lambda x: int(x, 0), default=0x8000)
    ap.add_argument('--ramdisk_offset', type=lambda x: int(x, 0), default=0x1000000)
    ap.add_argument('--second_offset', type=lambda x: int(x, 0), default=0xf00000)
    ap.add_argument('--tags_offset', type=lambda x: int(x, 0), default=0x100)
    ap.add_argument('--dtb_offset', type=lambda x: int(x, 0), default=0x1f00000)
    ap.add_argument('--pagesize', type=int, default=PAGE)
    ap.add_argument('--os_version', default='0.0.0')
    ap.add_argument('--os_patch_level', default='2000-00')
    ap.add_argument('--cmdline', default='')
    ap.add_argument('-o', '--output', required=True)
    a = ap.parse_args()

    kernel = open(a.kernel, 'rb').read()
    ramdisk = open(a.ramdisk, 'rb').read()
    second = open(a.second, 'rb').read() if a.second else b''
    dtb = open(a.dtb, 'rb').read() if a.dtb else b''

    if a.header_version == 0 and dtb:
        # v0 has no dtb fields: Qualcomm ABL expects the DTB appended to the kernel.
        kernel += dtb
        dtb = b''

    os_version = parse_version(a.os_version)
    os_patch = parse_patch(a.os_patch_level)
    os_version = (os_version | os_patch) & 0xffffffff

    # boot_img_hdr_v2 (1660 bytes before page padding).
    hdr = bytearray()
    hdr += MAGIC
    hdr += struct.pack('<I', len(kernel))
    hdr += struct.pack('<I', a.base + a.kernel_offset)
    hdr += struct.pack('<I', len(ramdisk))
    hdr += struct.pack('<I', a.base + a.ramdisk_offset)
    hdr += struct.pack('<I', len(second))
    hdr += struct.pack('<I', a.base + a.second_offset)
    hdr += struct.pack('<I', a.base + a.tags_offset)
    hdr += struct.pack('<I', a.pagesize)
    hdr += struct.pack('<I', a.header_version)
    hdr += struct.pack('<I', os_version)
    hdr += b'shim'.ljust(16, b'\0')
    hdr += a.cmdline.encode()[:512].ljust(512, b'\0')
    digest = hashlib.sha1(kernel + ramdisk + second).digest()
    hdr += digest.ljust(32, b'\0')  # id[8]
    hdr += b'\0' * 1024  # extra_cmdline
    if a.header_version >= 1:
        hdr += struct.pack('<I', 0)  # recovery_dtbo_size
        hdr += struct.pack('<Q', 0)  # recovery_dtbo_offset
        hdr += struct.pack('<I', 1660 if a.header_version == 2 else 1648)
    if a.header_version >= 2:
        hdr += struct.pack('<I', len(dtb))
        hdr += struct.pack('<Q', a.base + a.dtb_offset)

    want = {0: 1632, 1: 1648, 2: 1660}.get(a.header_version)
    assert want is not None and len(hdr) == want, (a.header_version, len(hdr))

    out = bytearray()
    out += pad(bytes(hdr), a.pagesize)
    out += pad(kernel, a.pagesize)
    out += pad(ramdisk, a.pagesize)
    if second:
        out += pad(second, a.pagesize)
    if dtb:
        out += pad(dtb, a.pagesize)
    open(a.output, 'wb').write(out)
    print(f'{a.output}: {len(out)} bytes')


if __name__ == '__main__':
    main()
