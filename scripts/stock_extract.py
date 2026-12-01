"""Extract the required files from the pinned OxygenOS OTA.

Uses pinned OTA metadata, verified operations and a sparse EXT4 image.
Extracted files must match the pinned per-file SHA-256.
"""
import argparse
import bisect
import bz2
import collections
import concurrent.futures
import hashlib
import io
import json
import lzma
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile

from scripts.payload import fields

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "oxygenos-sources.json").read_text(encoding="utf8"))
APKS = json.loads((ROOT / "oxygenos-apks.json").read_text(encoding="utf8"))
EXTENT = re.compile(r"^\s*\d+:\s*(\d+)\.\.\s*(\d+)\s*\|\s*(\d+)\s*:\s*(\d+)\.\.\s*(\d+)\s*\|\s*(\d+)", re.M)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


class HttpRange(io.RawIOBase):
    def __init__(self, url, size):
        self.url = url
        self.size = size
        self.pos = self.transferred = 0
        self.lock = threading.Lock()

    def get(self, offset, length):
        check(0 <= offset < offset + length <= self.size, "Range outside OTA")
        req = urllib.request.Request(self.url, headers={
            "Range": f"bytes={offset}-{offset+length-1}",
            "Accept-Encoding": "identity", "User-Agent": "OPCamera-stock/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            check(r.status == 206, "Server refused HTTP Range")
            check(r.headers.get("Content-Range") ==
                  f"bytes {offset}-{offset+length-1}/{self.size}", "Incorrect Content-Range")
            data = r.read(length+1)
        check(len(data) == length, "Truncated range")
        with self.lock:
            self.transferred += len(data)
        return data

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = offset + (self.pos if whence == 1 else self.size if whence == 2 else 0)
        check(self.pos >= 0, "Negative ZIP offset")
        return self.pos

    def read(self, length=-1):
        length = self.size-self.pos if length < 0 else min(length, self.size-self.pos)
        if length <= 0:
            return b""
        data = self.get(self.pos, length)
        self.pos += length
        return data


class LocalRange(io.FileIO):
    def __init__(self, path, size):
        super().__init__(path, "rb")
        self.size = size
        if os.fstat(self.fileno()).st_size != size:
            self.close()
            raise ValueError("Unexpected local OTA ZIP size")
        self.lock = threading.Lock()

    def get(self, offset, length):
        check(0 <= offset < offset + length <= self.size, "Range outside OTA")
        with self.lock:
            self.seek(offset)
            data = self.read(length)
        check(len(data) == length, "Truncated local OTA range")
        return data


class OTA:
    def __init__(self, cache, source):
        self.cache = cache
        self.source = source
        with zipfile.ZipFile(source) as z:
            check("payload.bin" in z.namelist(), "Missing payload.bin in OTA ZIP")
            p = z.getinfo("payload.bin")
            check(p.compress_type == zipfile.ZIP_STORED, "Compressed payload.bin unsupported")
            h = source.get(p.header_offset, 30)
            check(h[:4] == b"PK\x03\x04", "Invalid local ZIP header")
            nl, xl = struct.unpack_from("<HH", h, 26)
            base = p.header_offset + 30 + nl + xl
            magic, version, length, siglen = struct.unpack(">4sQQI", source.get(base,24))
            check(magic == b"CrAU" and version == 2 and 0 < length < 16*1024*1024
                  and 24+length+siglen <= p.file_size,
                  "Unsupported OTA format")
            manifest = source.get(base+24, length)
            check(digest(manifest) == SPEC["manifest_sha256"], "Unexpected OTA manifest")
            self.start = base+24+length+siglen
            self.end = base+p.file_size
        self.block = dict(fields(manifest))[3]
        self.parts = {dict(fields(v))[1].decode(): v for k,v in fields(manifest) if k == 13}


class Partition:
    def __init__(self, ota, name, image):
        self.ota, self.name, self.image = ota, name, image
        self.cache = collections.OrderedDict()
        self.written = set()
        self.rawdir = ota.cache / name
        if isinstance(ota.source, HttpRange):
            self.rawdir.mkdir(parents=True, exist_ok=True)
        info = dict(fields(ota.parts[name]))
        self.size = dict(fields(info[7]))[1]
        image.touch()
        if os.name == "nt":
            subprocess.run(["fsutil", "sparse", "setflag", str(image)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.f = image.open("r+b")
        self.f.truncate(self.size)
        self.ops = []
        for k, op in fields(ota.parts[name]):
            if k != 8:
                continue
            a = dict(fields(op))
            check(a[1] in (0,1,6,7,8), "Incremental operation unsupported")
            ext = [dict(fields(v)) for key,v in fields(op) if key == 6]
            total = sum(e[2]*ota.block for e in ext)
            at = 0
            for e in ext:
                start, length = e[1]*ota.block, e[2]*ota.block
                check(0 <= start < start+length <= self.size, "Invalid OTA extent")
                self.ops.append((start,start+length,a,at,total))
                at += length
        self.ops.sort(key=lambda x:x[0])
        self.starts = [o[0] for o in self.ops]

    def close(self):
        self.f.close()

    def raw(self, a):
        off, size = a[2], a[3]
        check(0 <= off < off+size <= self.ota.end-self.ota.start, "Operation outside payload")
        if isinstance(self.ota.source, LocalRange):
            data = self.ota.source.get(self.ota.start+off, size)
            check(hashlib.sha256(data).digest() == a[8], "OTA operation checksum mismatch")
            return data
        p = self.rawdir / f"{off}-{size}.bin"
        if p.exists():
            data = p.read_bytes()
        else:
            data = self.ota.source.get(self.ota.start+off, size)
            check(hashlib.sha256(data).digest() == a[8], "OTA operation checksum mismatch")
            tmp = p.with_suffix(".partial")
            tmp.write_bytes(data)
            tmp.replace(p)
        check(len(data) == size and hashlib.sha256(data).digest() == a[8],
              "Cached operation checksum mismatch")
        return data

    def load(self, o):
        start,end,a,at,total = o
        if a[1] in (6,7):
            data = bytes(total)
        else:
            key = a[2],a[3]
            if key not in self.cache:
                data = {0: lambda x:x,1:bz2.decompress,8:lzma.decompress}[a[1]](self.raw(a))
                check(len(data) == total, "Operation decoded size mismatch")
                self.cache[key] = data
                if len(self.cache) > 24:
                    self.cache.popitem(last=False)
            self.cache.move_to_end(key)
            data = self.cache[key]
        if (start,end) not in self.written:
            self.f.seek(start)
            self.f.write(data[at:at+end-start])
            self.written.add((start,end))
        return data

    def intersect(self, offset, length):
        check(0 <= offset <= offset+length <= self.size, "Read outside partition")
        while length:
            i = bisect.bisect_right(self.starts,offset)-1
            check(i >= 0, "Unmapped partition range")
            o = self.ops[i]
            check(offset < o[1], "Partition extent gap")
            n = min(length,o[1]-offset)
            yield o,offset,n
            offset += n
            length -= n

    def read(self, offset, length):
        out = bytearray()
        for o,off,n in self.intersect(offset,length):
            at = o[3]+off-o[0]
            out.extend(self.load(o)[at:at+n])
        return bytes(out)

    def materialize(self, ranges):
        jobs = {}
        for start,length in ranges:
            for o,_,_ in self.intersect(start,length):
                a = o[2]
                if a[1] not in (6,7) and not (self.rawdir/f"{a[2]}-{a[3]}.bin").exists():
                    jobs[a[2]] = a
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(self.raw,jobs.values()))
        for start,length in ranges:
            for o,_,_ in self.intersect(start,length):
                self.load(o)
        self.f.flush()




def stock_rows():
    return list(APKS.values())+SPEC["files"]


def extract_all(rows, ota, stock, erofs=None):
    from scripts.ext4 import Ext4
    for partition in sorted({row["partition"] for row in rows}):
        part=Partition(ota,partition,ota.cache/(partition+".img"))
        try:
            fs=Ext4(part)
            for row in rows:
                if row["partition"]!=partition:continue
                b=fs.read(fs.resolve(row["source_path"]))
                check(digest(b)==row["sha256"],"Stock file SHA256 mismatch: "+row["source_path"])
                out=stock/row["stock_path"];out.parent.mkdir(parents=True,exist_ok=True)
                tmp=out.with_suffix(out.suffix+".partial");tmp.write_bytes(b);tmp.replace(out)
                print("Extracted",row["stock_path"],flush=True)
        finally:part.close()
