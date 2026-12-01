"""Apply a hash-checked binary delta to an OxygenOS file."""
import hashlib


def apply_delta(source, spec):
    if hashlib.sha256(source).hexdigest() != spec["input_sha256"]:
        raise ValueError("Stock binary preimage mismatch")
    out = bytearray()
    for op in spec["operations"]:
        if op[0] == "copy":
            off, length = op[1:]
            if not 0 <= off < off+length <= len(source):
                raise ValueError("Invalid copy operation")
            data = source[off:off+length]
        elif op[0] == "literal":
            data = bytes.fromhex(op[1])
        elif op[0] == "fill":
            byte,length = op[1:]
            if not 0 <= byte <= 255 or not 0 < length <= spec["output_size"]:
                raise ValueError("Invalid fill operation")
            data = bytes([byte])*length
        else:
            raise ValueError("Unknown delta operation")
        if len(out)+len(data)>spec["output_size"]:
            raise ValueError("Delta exceeds expected output size")
        out.extend(data)
    if len(out)!=spec["output_size"] or hashlib.sha256(out).hexdigest()!=spec["output_sha256"]:
        raise ValueError("Stock binary delta output mismatch")
    return bytes(out)
