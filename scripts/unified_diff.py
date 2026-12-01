"""Strict LF unified-diff application for existing Smali files.

No fuzzy matching, offset search, new/deleted paths or external programs.
The caller also verifies the complete input and output file SHA-256.
"""
import re

HUNK = re.compile(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?: .*)?\n")


def apply(original, diff, path):
    lines = original.splitlines(keepends=True)
    patch = diff.splitlines(keepends=True)
    if patch[:2] != ["--- a/" + path + "\n", "+++ b/" + path + "\n"]:
        raise ValueError("Unexpected unified diff paths: " + path)
    result = []
    pos = 0
    i = 2
    if i == len(patch):
        raise ValueError("Empty unified diff")
    while i < len(patch):
        match = HUNK.fullmatch(patch[i])
        if not match:
            raise ValueError("Invalid hunk header: " + path)
        a, ac, b, bc = match.groups()
        ac = 1 if ac is None else int(ac)
        bc = 1 if bc is None else int(bc)
        start = int(a) - (ac != 0)
        new_start = int(b) - (bc != 0)
        if not pos <= start <= start + ac <= len(lines):
            raise ValueError("Invalid or overlapping hunk range: " + path)
        result.extend(lines[pos:start])
        if len(result) != new_start:
            raise ValueError("Incorrect output hunk offset: " + path)
        pos = start
        i += 1
        used = produced = 0
        changed = False
        while i < len(patch) and not patch[i].startswith("@@ "):
            line = patch[i]
            if not line.endswith("\n") or line[0] not in " +-":
                raise ValueError("Unsupported unified diff line: " + path)
            mark, content = line[0], line[1:]
            if mark != "+":
                if used >= ac or pos >= len(lines) or lines[pos] != content:
                    raise ValueError("Unified diff context/preimage mismatch: " + path)
                pos += 1
                used += 1
            if mark != "-":
                result.append(content)
                produced += 1
            changed |= mark != " "
            i += 1
        if used != ac or produced != bc or not changed:
            raise ValueError("Incorrect hunk line counts: " + path)
    result.extend(lines[pos:])
    return "".join(result)
