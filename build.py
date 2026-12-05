#!/usr/bin/env python3
"""Build OPCamera from the pinned official OxygenOS OTA."""
import argparse
import re
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import zipfile

from scripts import hfr_native, profiles, release, stock_extract, stock_native, toolchain as tc, unified_diff

ROOT = Path(__file__).resolve().parent
SPEC = stock_extract.SPEC
APKS = stock_extract.APKS


def sha(b):return hashlib.sha256(b).hexdigest()
def require(value,message):
    if not value:raise ValueError(message)
def read_json(p):return json.loads(Path(p).read_text(encoding="utf-8-sig"))
def write(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(b)
def verify_input(inputs,p,h):
    f=inputs/p
    require(f.is_file() and tc.filehash(f)==h,"Missing or incompatible donor file: "+p)
    return f

def apply_binary(data,patch):
    require(sha(data)==patch["input_sha256"],"Binary patch preimage mismatch")
    out=bytearray(data)
    last=len(data)
    for off,count,h in reversed(patch["edits"]):
        require(0<=off<=off+count<=last,"Overlapping or invalid binary edits")
        out[off:off+count]=bytes.fromhex(h);last=off
    require(sha(out)==patch["output_sha256"],"Binary patch output mismatch")
    return bytes(out)

def apply_smali(data,patch,tools,work,layers=()):
    require(sha(data)==patch["input_sha256"],"DEX preimage mismatch")
    work.mkdir(parents=True,exist_ok=True)
    dex=work/"original.dex";dex.write_bytes(data);smali=work/"smali"
    tc.run(tools["java"],"-cp",tools["smali"],"com.android.tools.smali.baksmali.Main","disassemble",dex,"-o",smali)
    current_hash=sha(data)
    for patch in (patch,*layers):
        require(current_hash==patch["input_sha256"],"DEX layer preimage mismatch")
        for edit in patch["files"]:
            p=smali/edit["path"]
            require(p.resolve().is_relative_to(smali.resolve()),"Invalid patch path")
            require(p.exists()!=edit.get("new",False),"Unexpected class presence: "+edit["path"])
            original=p.read_text(encoding="utf8") if p.exists() else ""
            require(sha(original.encode())==edit["input_sha256"],"Smali preimage mismatch: "+edit["path"])
            diff_path=(ROOT/edit["patch"]).resolve()
            require(diff_path.is_relative_to((ROOT/"patches").resolve()) and diff_path.suffix==".patch","Invalid diff path")
            patched=unified_diff.apply(original,diff_path.read_text(encoding="utf8"),edit["path"])
            require(sha(patched.encode())==edit["output_sha256"],"Smali output mismatch: "+edit["path"])
            if edit.get("remove",False):p.unlink()
            else:
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_text(patched,encoding="utf8",newline="\n")
        output=work/"patched.dex"
        tc.run(tools["java"],"-cp",tools["smali"],"com.android.tools.smali.smali.Main","assemble",smali,"-o",output)
        b=output.read_bytes()
        require(sha(b)==patch["output_sha256"],"Assembled DEX differs from verified reference")
        current_hash=sha(b)
    return b


def local_key(tools):
    directory=ROOT/".keys";directory.mkdir(exist_ok=True)
    key=directory/"opcamera.p12";password=directory/"password.txt"
    require(key.exists()==password.exists(),"Incomplete signing key; restore your original key/password pair")
    if not key.exists():
        password.write_text(secrets.token_urlsafe(32),encoding="ascii")
        if os.name!="nt":password.chmod(0o600)
        tc.run(tools["keytool"],"-genkeypair","-keystore",key,"-storetype","PKCS12","-alias","opcamera","-keyalg","RSA","-keysize","3072","-validity","10000","-dname","CN=OPCamera local build","-storepass:file",password)
        if os.name!="nt":key.chmod(0o600)
    return key,password

def verify_apk(p,cfg,tools):
    tc.run(*tools["apksigner"],"verify","--verbose",p)
    tc.run(tools["align"],"-c","-P","16","4",p)
    with zipfile.ZipFile(p) as z:
        require(z.testzip() is None,"APK CRC failure")
        require(set(z.namelist())==set(cfg["entries"]),"Unexpected APK entry list")
        for name,h in cfg["entries"].items():
            require(sha(z.read(name))==h,"APK entry differs from reference: "+name)

def validate_apk_hash_bindings(staging,manifest):
    # The boot validator and broker must refer to the exact packaged APKs.
    camera=manifest["system/app/OnePlusCamera/OnePlusCamera.apk"]
    service=manifest["system/app/OnePlusCameraService/OnePlusCameraService.apk"]
    for name in ("boot-status.sh","identity-supervisor.sh"):
        script=(staging/name).read_text("utf8")
        require("@APK_SHA256@" not in script and "@SERVICE_APK_SHA256@" not in script,
                "Unresolved APK hash placeholder: "+name)
        require(camera in script and service in script,
                "APK hash binding mismatch: "+name)


def validate_staging(staging):
    items={p.relative_to(staging).as_posix():p for p in staging.rglob("*") if p.is_file()}
    manifest={n:tc.filehash(p) for n,p in items.items()}
    for line in (staging/"blob-allowed-hashes.txt").read_text(encoding="utf8").splitlines():
        p,h,*_=line.split()
        require(manifest["system/"+p]==h,"Native payload allowlist mismatch: "+p)
    rom_required = staging/"rom-required-hashes.txt"
    if rom_required.exists():
        for line in rom_required.read_text(encoding="utf8").splitlines():
            p,h=line.split()
            require(len(h)==64 and "system/"+p not in items,"Redundant or invalid ROM dependency: "+p)
    validate_apk_hash_bindings(staging,manifest)
    require("broker.jar" not in items,"Legacy standalone broker payload")
    require(not any(n.startswith("system/bin/") for n in items),"Unexpected system binary")
    require(not any(n.startswith("system/framework/") for n in items),"Unexpected framework payload")
    require("system/etc/permissions/opcamera-library.xml" not in items,"Unexpected extra framework registration")
    return manifest


def package(staging,output,universal=False):
    if universal:
        manifest={p.relative_to(staging).as_posix():tc.filehash(p)
                  for p in staging.rglob("*") if p.is_file()}
    else:
        manifest=validate_staging(staging)
    write(staging/"SHA256SUMS.txt","".join(h+"  "+n+"\n" for n,h in sorted(manifest.items())).encode())
    output.parent.mkdir(parents=True,exist_ok=True)
    tmp=output.with_suffix(".partial")
    with zipfile.ZipFile(tmp,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p in sorted(staging.rglob("*")):
            if not p.is_file():continue
            n=p.relative_to(staging).as_posix()
            i=zipfile.ZipInfo(n);i.create_system=3
            i.external_attr=(0o100755 if n.endswith(".sh") else 0o100644)<<16
            z.writestr(i,p.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    with zipfile.ZipFile(tmp) as z:
        require(z.testzip() is None,"ZIP CRC failure")
        require(len(z.namelist())==len(set(z.namelist())),"Duplicate ZIP entries")
        require(set(z.namelist())==set(manifest)|{"SHA256SUMS.txt"},"Unexpected ZIP content")
        for n,h in manifest.items():require(sha(z.read(n))==h,"ZIP checksum mismatch: "+n)
    tmp.replace(output)
    print("Built:",output,"\nSHA-256:",tc.filehash(output),"\nVerified payload entries:",len(manifest),flush=True)

def stock_apk(stock, dest, cfg, tools, key, pw, work, alias="opcamera"):
    work.mkdir(parents=True,exist_ok=True)
    original = verify_input(stock,cfg["stock_path"],cfg["sha256"])
    dexdir = work/"dex"
    unsigned,aligned = work/"unsigned.apk",work/"aligned.apk"
    with zipfile.ZipFile(original) as a, zipfile.ZipFile(unsigned,"w",allowZip64=False) as z:
        for i in a.infolist():
            name = i.filename
            if name in cfg["remove"]:
                continue
            data = a.read(name)
            if name in cfg["patches"]:
                spec = cfg["patches"][name]
                kind = spec["kind"]
                meta=read_json(ROOT/spec["path"])
                if kind=="smali":
                    layers=[read_json(ROOT/path) for path in spec.get("layers",[])]
                    data=apply_smali(data,meta,tools,work/name,layers)
                elif kind=="binary":data=apply_binary(data,meta)
                else:raise ValueError("Unknown stock APK patch type")
            if name == "AndroidManifest.xml" and "manifest_post_patch" in cfg:
                data = apply_binary(data, read_json(ROOT/cfg["manifest_post_patch"]))
            require(sha(data)==cfg["entries"][name],"Stock APK output mismatch: "+name)
            # Original OEM ZIP extra fields include stale alignment metadata.
            i.extra=b""
            z.writestr(i,data)
        for name,source in cfg["add"].items():
            data=verify_input(stock,source["stock_path"],source["sha256"]).read_bytes()
            require(sha(data)==cfg["entries"][name],"Stock DSP asset mismatch: "+name)
            z.writestr(name,data)
        if cfg.get("embed_broker"):
            for name,data in broker_entries(stock,tools,work).items():
                require(name not in z.namelist(),"Duplicate embedded broker DEX: "+name)
                require(sha(data)==cfg["entries"][name],"Embedded broker DEX mismatch: "+name)
                z.writestr(name,data,compress_type=zipfile.ZIP_DEFLATED)
    tc.run(tools["align"],"-P","16","-f","4",unsigned,aligned)
    dest.parent.mkdir(parents=True,exist_ok=True)
    tc.run(*tools["apksigner"],"sign","--ks",key,"--ks-key-alias",alias,
           "--ks-pass","file:"+str(pw),"--v1-signing-enabled","false","--v2-signing-enabled","true",
           "--v3-signing-enabled","true","--v4-signing-enabled","false","--out",dest,aligned)
    verify_apk(dest,cfg,tools)


def stage_files(stock, staging, rows):
    for row in rows:
        destination = row["destination"]
        if "generated_config" in row:
            data = (ROOT/row["generated_config"]).read_bytes()
        else:
            data = verify_input(stock,row["stock_path"],row["sha256"]).read_bytes()
            for patch in row.get("patches",[]):
                spec = read_json(ROOT/patch["path"])
                if patch["kind"] == "delta":
                    data = stock_native.apply_delta(data,spec)
                elif patch["kind"] == "binary":
                    data = apply_binary(data,spec)
                else:
                    raise ValueError("Unknown native patch type: "+patch["kind"])
        require(sha(data)==row["output_sha256"],"Staged file hash mismatch: "+destination)
        write(staging/destination,data)


def broker_entries(stock, tools, work):
    meta=read_json(ROOT/"patches/common/smali/IdentityBroker/classes/metadata.json")
    folder=work/"broker-smali";folder.mkdir()
    for edit in meta["files"]:
        p=folder/edit["path"]
        require(p.resolve().is_relative_to(folder.resolve()),"Invalid broker path")
        diff=(ROOT/edit["patch"]).read_text("utf8")
        data=unified_diff.apply("",diff,edit["path"])
        require(sha(data.encode())==edit["output_sha256"],"Broker source mismatch")
        p.parent.mkdir(parents=True,exist_ok=True);p.write_text(data,"utf8",newline="\n")
    output=work/"broker.dex"
    tc.run(tools["java"],"-cp",tools["smali"],"com.android.tools.smali.smali.Main","assemble",folder,"-o",output)
    require(tc.filehash(output)==meta["output_sha256"],"Broker DEX mismatch")
    camera=next(cfg for cfg in APKS.values() if cfg["stock_path"]=="OnePlusCamera.apk")
    with zipfile.ZipFile(verify_input(stock,camera["stock_path"],camera["sha256"])) as src:
        return {"classes2.dex":output.read_bytes(),"classes3.dex":src.read("classes5.dex"),"classes4.dex":src.read("classes26.dex")}


def stage_profile(target,work,stock,tools,key,pw,args,cache):
    cfg=profiles.load(target)
    apks=profiles.resolve_apks(APKS,cfg)
    native_rows=profiles.resolve_native(SPEC["files"],cfg)
    staging = work/"module"
    profiles.stage_module(staging,cfg,native_rows)
    stage_files(stock,staging,native_rows)
    if cfg["hfr_shim"]:hfr_native.stage(staging,args.hfr_ndk)
    for dest,apk_cfg in apks.items():
        previous = cache.get(dest)
        if previous and previous[0] == apk_cfg:
            (staging/dest).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(previous[1],staging/dest)
        else:
            stock_apk(stock,staging/dest,apk_cfg,tools,key,pw,work/Path(dest).stem,args.signing_alias)
            cache[dest]=(apk_cfg,staging/dest)
    if not release.read_metadata()["version"]:
        prop=staging/"module.prop";prop.write_text(prop.read_text("utf8").replace("version=\n","version=dev\n").replace("versionCode=0\n","versionCode=1\n"),"utf8",newline="\n")
    profiles.configure_metadata(staging,cfg)
    if cfg["extract_jni"]:
        # Legacy bundled-system-app scanning needs a real ARM64 library directory.
        camera_dir=staging/"system/app/OnePlusCamera"
        with zipfile.ZipFile(camera_dir/"OnePlusCamera.apk") as apk:
            native_entries=sorted(n for n in apk.namelist()
                                  if re.fullmatch(r"lib/arm64-v8a/lib[A-Za-z0-9_.-]+[.]so",n))
            require(len(native_entries)==len(set(native_entries))==22,"Unexpected Camera APK ARM64 library set")
            hashes=[]
            for n in native_entries:
                dest="lib/arm64/"+n.rsplit("/",1)[1]
                data=apk.read(n)
                write(camera_dir/dest,data)
                hashes.append(sha(data)+"  "+dest+"\n")
            write(staging/"app-native-hashes.txt","".join(hashes).encode("ascii"))
    apkhash=tc.filehash(staging/"system/app/OnePlusCamera/OnePlusCamera.apk")
    servicehash=tc.filehash(staging/"system/app/OnePlusCameraService/OnePlusCameraService.apk")
    for name in ("boot-status.sh","identity-supervisor.sh"):
        f=staging/name;f.write_text(f.read_text("utf8").replace("@APK_SHA256@",apkhash).replace("@SERVICE_APK_SHA256@",servicehash),"utf8",newline="\n")
    validate_staging(staging)
    return staging


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--online-zip",action="store_true",help="Fetch byte ranges from the official OxygenOS OTA (default)")
    source.add_argument("--local-zip",type=Path,help="Read the same official OTA from a local ZIP")
    parser.add_argument("--stock",type=Path,default=ROOT/".work"/"oxygenos-files",help="Cache for verified extracted files")
    parser.add_argument("--cache",type=Path,default=ROOT/".work"/"oos1122",help="Cache for verified OTA operations")
    parser.add_argument("--offline",action="store_true",help="Disable all downloads; use a local ZIP or a populated stock cache")
    parser.add_argument("--hfr-ndk", type=Path, help="Android NDK r29 or its LLVM prebuilt directory")
    parser.add_argument("--target", choices=[profiles.UNIVERSAL,*profiles.available()], help="Compatibility profile (default: universal)")
    parser.add_argument("--android-sdk",type=int,help="Select the unique validated profile for this SDK")
    parser.add_argument("--output",type=Path,help="Override the ZIP path derived from module/module.prop")
    parser.add_argument("--signing-key",type=Path,help="Existing PKCS12 key with alias opcamera")
    parser.add_argument("--signing-password-file",type=Path,help="Password file for the existing PKCS12 key")
    parser.add_argument("--jdk",type=Path)
    parser.add_argument("--jadx",type=Path)
    parser.add_argument("--sdk",type=Path)
    parser.add_argument("--signing-alias",default="opcamera",help="Alias for an existing local signing key")
    args = parser.parse_args()
    target = profiles.select(args.target,args.android_sdk)
    print("Compatibility target:",target,flush=True)
    require(sys.version_info >= (3,12),"Python 3.12+ required")
    if args.online_zip and args.offline:
        parser.error("--online-zip and --offline cannot be combined")
    if (args.signing_key is None) != (args.signing_password_file is None):
        parser.error("--signing-key and --signing-password-file must be provided together")
    output = args.output or ROOT/"dist"/profiles.zip_name(release.read_metadata()["version"] or "dev",target)
    require(not output.exists(),"Output already exists; choose another --output")

    stock = args.stock.resolve()
    rows = stock_extract.stock_rows()
    missing = [row for row in rows if not (stock/row["stock_path"]).is_file() or tc.filehash(stock/row["stock_path"])!=row["sha256"]]
    require(not (args.offline and missing and args.local_zip is None),"Offline mode: supply --local-zip or populate the stock cache")
    if args.local_zip is not None:
        # Check an explicit ZIP even when every extracted file is cached.
        with stock_extract.LocalRange(args.local_zip, SPEC["zip_size"]) as source:
            ota = stock_extract.OTA(args.cache.resolve(),source)
            tc.OFFLINE = args.offline
            tools = tc.bootstrap(args.jdk,args.jadx,args.sdk,False)
            if missing:
                stock_extract.extract_all(missing,ota,stock,None)
    else:
        tc.OFFLINE = args.offline
        tools = tc.bootstrap(args.jdk,args.jadx,args.sdk,False)
        if missing:
            with stock_extract.HttpRange(SPEC["url"],SPEC["zip_size"]) as source:
                ota = stock_extract.OTA(args.cache.resolve(),source)
                stock_extract.extract_all(missing,ota,stock,None)
                print("OTA bytes downloaded:",source.transferred,flush=True)

    if args.signing_key:
        key, pw = args.signing_key.resolve(), args.signing_password_file.resolve()
        require(key.is_file() and pw.is_file(),"Missing signing key or password file")
    else:
        key,pw = local_key(tools)
    workroot = ROOT/".work"
    workroot.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="stock-build-",dir=workroot) as d:
        work = Path(d)
        cache={}
        names=profiles.available() if target==profiles.UNIVERSAL else [target]
        stages={name:stage_profile(name,work/name,stock,tools,key,pw,args,cache) for name in names}
        if target==profiles.UNIVERSAL:
            staging=work/"universal"
            profiles.compose_universal(stages,staging)
            package(staging,output.resolve(),universal=True)
        else:
            package(stages[target],output.resolve())


if __name__ == "__main__":
    try:
        main()
    except (ValueError,OSError,subprocess.CalledProcessError,zipfile.BadZipFile) as e:
        print("Build failed:",e,file=sys.stderr)
        sys.exit(1)
