"""Resolve an explicit, validated compatibility profile over common donor data."""
from copy import deepcopy
import json
from pathlib import Path
import shutil

from scripts import hfr_native

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = "android-17-kernel419"
UNIVERSAL = "universal"

def read(path):
    return json.loads(path.read_text("utf8"))

def available():
    return sorted(p.stem for p in (ROOT / "profiles").glob("*.json"))

def load(name=DEFAULT):
    if name not in available():
        raise ValueError(f"Unknown compatibility profile: {name}")
    cfg = read(ROOT / "profiles" / f"{name}.json")
    if set(cfg) != {"android_sdk", "kernel_family", "rtb_policy",
                   "module_overlay", "dex_layers", "native_patches", "extract_jni", "hfr_shim"}:
        raise ValueError(f"Invalid compatibility profile: {name}")
    return cfg

def select(target=None, sdk=None):
    if target == UNIVERSAL:
        if sdk is not None: raise ValueError("Universal target cannot be restricted to one SDK")
        return target
    if target is not None:
        cfg = load(target)
        if sdk is not None and cfg["android_sdk"] != sdk:
            raise ValueError("Target and Android SDK disagree")
        return target
    if sdk is None:
        return UNIVERSAL
    matches = [name for name in available() if load(name)["android_sdk"] == sdk]
    if len(matches) != 1:
        raise ValueError(f"SDK {sdk} has no unique validated target; select --target")
    return matches[0]

def patch_meta(path, namespace):
    p = (ROOT / path).resolve()
    if not p.is_relative_to((ROOT / "patches" / namespace).resolve()):
        raise ValueError(f"Patch outside {namespace}: {path}")
    return read(p)

def resolve_apks(base, cfg):
    result = deepcopy(base)
    for apk, entries in cfg["dex_layers"].items():
        for name, paths in entries.items():
            entry = result[apk]["patches"][name]
            if entry["kind"] != "smali" or not paths:
                raise ValueError("Invalid DEX layer")
            expected = result[apk]["entries"][name]
            for path in paths:
                meta = patch_meta(path, "android")
                if meta["input_sha256"] != expected:
                    raise ValueError(f"DEX layer preimage mismatch: {path}")
                expected = meta["output_sha256"]
            entry["layers"] = paths
            result[apk]["entries"][name] = expected
    return result

def resolve_native(base, cfg):
    rows = deepcopy(base)
    by_dest = {row["destination"]: row for row in rows}
    for dest, patches in cfg["native_patches"].items():
        row = by_dest[dest]
        for spec in patches:
            meta = patch_meta(spec["path"], "rom")
            if spec["kind"] != "binary" or meta["input_sha256"] != row["output_sha256"]:
                raise ValueError(f"Native layer preimage mismatch: {dest}")
            row.setdefault("patches", []).append(spec)
            row["output_sha256"] = meta["output_sha256"]
    return rows

def native_manifest(rows, cfg):
    items = {r["destination"].removeprefix("system/"): (r["output_sha256"], r["sha256"])
             for r in rows}
    if cfg["hfr_shim"]:
        name = "vendor/lib/hw/camera.qcom.so"
        if items[name][0] != hfr_native.DONOR_SHA:
            raise ValueError("HFR shim requires the original CamX donor")
        items[name] = (hfr_native.SHIM_SHA, hfr_native.DONOR_SHA)
        items["vendor/lib/hw/camera.qcom.stock.so"] = (hfr_native.DONOR_SHA, hfr_native.DONOR_SHA)
    return "".join(f"{p} {output} {donor}\n" for p, (output, donor) in sorted(items.items()))

def stage_module(staging, cfg, rows):
    shutil.copytree(ROOT / "module", staging, ignore=shutil.ignore_patterns("update*.json"))
    if cfg["module_overlay"]:
        overlay = (ROOT / cfg["module_overlay"]).resolve()
        if not overlay.is_relative_to((ROOT / "profiles/module-overlays").resolve()):
            raise ValueError("Invalid module overlay path")
        if not overlay.is_dir():
            raise ValueError("Missing module overlay")
        shutil.copytree(overlay, staging, dirs_exist_ok=True)
    (staging / "blob-allowed-hashes.txt").write_text(native_manifest(rows, cfg), "ascii", newline="\n")

def configure_metadata(staging, cfg):
    # All profiles use the same module.prop and update feed.
    pass

def zip_name(version, target):
    if target == UNIVERSAL:
        from scripts.release import zip_name as release_zip_name
        return release_zip_name(version)
    return f"OPCamera-v{version}-6-6T-{target}-test.zip"

def compose_universal(stages, output):
    """Deduplicate identical files; store mutually exclusive files outside system/."""
    import hashlib
    if set(stages) != set(available()):
        raise ValueError("Incomplete universal profile set")
    payloads = {}
    for name, stage in stages.items():
        installer = stage / "customize.sh"
        installer.rename(stage / "install-profile.sh")
        payloads[name] = {p.relative_to(stage).as_posix(): p.read_bytes()
                          for p in stage.rglob("*") if p.is_file()}
    common = set.intersection(*(set(v) for v in payloads.values()))
    first = next(iter(payloads.values()))
    common = {n for n in common if all(v[n] == first[n] for v in payloads.values())}
    # A profile always has its own device gate, even if gates become identical.
    common.discard("check-device.sh")
    if "module.prop" not in common:
        raise ValueError("Universal module metadata must be identical")
    def put(path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    for n in sorted(common):
        put(output / n, first[n])
    for name, files in payloads.items():
        folder = output / "variants" / name
        for n in sorted(set(files) - common):
            put(folder / "files" / n, files[n])
        manifest = "".join(hashlib.sha256(data).hexdigest()+"  "+n+"\n"
                           for n,data in sorted(files.items()))
        put(folder / "selected.sha256", manifest.encode("ascii"))
    put(output / "customize.sh", (ROOT / "installer/select-profile.sh").read_bytes())
