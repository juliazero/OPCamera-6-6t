"""Build the verified ARM32 HFR compatibility layer from source."""
import hashlib
import os
import platform
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DONOR_SHA = "96f97f4dc3f3bb3301a15c19f935936864fc973e9a4475d381b8928c8461af0e"
# NDK r29 produces identical loadable segments on these hosts. The ELF
# compiler comment and section-table offset differ; pin both complete files.
SHIM_SHA_BY_HOST = {
    "Windows": "ca1684f482a2527818cc7cf00fbff7dab93a9caffee03da17cd5e2e5e5a51cac",
    "Linux": "6388c7e5309355a7e33d019593cb1a84804cbe9a85fcf679c2e07729f4fe4453",
}


def shim_sha():
    system = platform.system()
    if system not in SHIM_SHA_BY_HOST:
        raise ValueError(f"HFR output has not been verified on {system}")
    return SHIM_SHA_BY_HOST[system]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def host_compiler():
    system = platform.system()
    hosts = {"Windows": ("windows-x86_64", "clang.exe"),
             "Linux": ("linux-x86_64", "clang"),
             "Darwin": ("darwin-x86_64", "clang")}
    if system not in hosts:
        raise ValueError(f"Unsupported NDK host: {system}")
    return hosts[system]


def locate_ndk(explicit=None):
    host, compiler = host_compiler()
    candidates = [explicit, os.environ.get("ANDROID_NDK_HOME"),
                  os.environ.get("ANDROID_NDK_ROOT"), ROOT / ".tools/hfr-ndk-r29"]
    sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    if sdk:
        candidates.append(Path(sdk) / "ndk/29.0.14206865")
    for candidate in candidates:
        if not candidate:
            continue
        ndk = Path(candidate).resolve()
        for llvm in (ndk, ndk / "toolchains/llvm/prebuilt" / host):
            if (llvm / "bin" / compiler).is_file() and (llvm / "sysroot").is_dir():
                return llvm
    raise ValueError("Android NDK r29 required for A15; specify --hfr-ndk")

def build(output, ndk=None):
    llvm = locate_ndk(ndk)
    src = ROOT / "native/hfr"
    subprocess.run([str(llvm / "bin" / host_compiler()[1]), "--target=armv7a-linux-androideabi29",
                    "--sysroot=" + str(llvm / "sysroot"), "-shared", "-fPIC",
                    "-O2", "-fvisibility=hidden", "-std=c11", "-Wall", "-Wextra",
                    "-Werror", "-I" + str(src / "include"), str(src / "shim.c"),
                    "-Wl,--no-undefined", "-Wl,-soname,libopcamera_hfrshim.so",
                    "-llog", "-ldl", "-o", str(output)], check=True)
    actual = digest(output)
    expected = shim_sha()
    if actual != expected:
        raise ValueError(f"HFR shim checksum mismatch: expected {expected}, got {actual}; verify NDK r29")

def stage(staging, ndk=None):
    folder = staging / "system/vendor/lib/hw"
    original = folder / "camera.qcom.so"
    if digest(original) != DONOR_SHA:
        raise ValueError("Unexpected HFR donor HAL")
    stock = folder / "camera.qcom.stock.so"
    original.rename(stock)
    build(original, ndk)
