"""Minimal protobuf field reader for Android OTA manifests."""


def varint(data, i):
    v = 0
    for shift in range(0, 70, 7):
        x = data[i]; i += 1
        v |= (x & 127) << shift
        if x < 128:
            return v, i
    raise ValueError("Invalid protobuf varint")

def fields(data):
    i = 0
    while i < len(data):
        t, i = varint(data, i)
        n, wire = t >> 3, t & 7
        if wire == 0:
            x, i = varint(data, i)
        elif wire == 2:
            length, i = varint(data, i)
            x = data[i:i+length]; i += length
        elif wire in (1, 5):
            length = 8 if wire == 1 else 4
            x = data[i:i+length]; i += length
        else:
            raise ValueError("Unsupported protobuf wire type")
        if i > len(data):
            raise ValueError("Truncated protobuf")
        yield n, x
