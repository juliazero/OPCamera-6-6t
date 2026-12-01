"""Download build tools locally, without system-wide installs or admin rights."""
from pathlib import Path
import hashlib, json, os, platform, re, shutil, subprocess, tarfile, urllib.request, zipfile
ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/".tools"
OFFLINE=False
JADX_SHA="1755e4242ade71a077438723689f404079592ec7764a3a0572f98fef94ebcbf3"
SMALI_SHA="31d8d8add65e5c7fcc130c9acc006a45466a1345155d722fb6577e0975136ecf"
SDK={
    "Windows":("windows","f16ccffd34de8790dede813a6c7d8e2c11a27b50"),
    "Linux":("linux","b0b6376977657e8ad9b969bacf4093601da2c6fb"),
    "Darwin":("macosx","199ae0047ee61e842f8ee0c6d3918e44fb9a1f83"),
}
EROFS={
    ("Windows","x86_64"):("Cygwin_x86_64","6df4e2c29a1ad1dc681c4bb02c0f4ae3986a5090638b5e2ad246fbf59c272504"),
    ("Linux","x86_64"):("Linux_x86_64","f6dab1ba9a1c73c91874912998a3b617ab1565aeca6808bdd0afa7d50583f43b"),
    ("Linux","aarch64"):("Linux_aarch64","72388a6c40efb9527bd9c70dc4f693ce9beb858de19b847ebdfa04a6cdd9d937"),
    ("Darwin","x86_64"):("Darwin_x86_64","6ad1eb81b18b56e542ea0cb657ccfd778ed147dd7b5737da19ea85ebbd27461d"),
    ("Darwin","aarch64"):("Darwin_aarch64","a173eb78c11f13cf6fff026f10752c4811e87cc95256061186906fb008ed5c41"),
}
def run(*a,**kw):
    return subprocess.run([str(x) for x in a],check=True,**kw)
def filehash(p,algo="sha256"):
    with open(p,"rb") as f:return hashlib.file_digest(f,algo).hexdigest()
def download(url,path,expected=None,algo="sha256"):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_file() and (expected is None or filehash(path,algo)==expected):
        return path
    if OFFLINE:raise ValueError("Offline mode: missing or invalid tool archive: "+str(path))
    tmp=path.with_suffix(path.suffix+".partial")
    print("Downloading",path.name,flush=True)
    req=urllib.request.Request(url,headers={"User-Agent":"OPCamera-build/1.0"})
    with urllib.request.urlopen(req,timeout=60) as r,tmp.open("wb") as f:
        if "text/html" in r.headers.get("Content-Type",""):
            raise ValueError("Download returned HTML. Download the file manually and use --rom.")
        total=0
        while True:
            data=r.read(1024*1024)
            if not data:break
            f.write(data);total+=len(data)
            if total%(64*1024*1024)<len(data):print("  downloaded",total//(1024*1024),"MiB",flush=True)
    if expected and filehash(tmp,algo)!=expected:
        tmp.unlink()
        raise ValueError("Download checksum mismatch: "+path.name)
    tmp.replace(path)
    return path
def unpack(archive,dest):
    dest.mkdir(parents=True,exist_ok=True)
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as z:
            for i in z.infolist():
                p=(dest/i.filename).resolve()
                if not p.is_relative_to(dest.resolve()):
                    raise ValueError("Unsafe tool archive path")
                z.extract(i,dest)
                mode=(i.external_attr>>16)&0o777
                if mode and p.is_file():p.chmod(mode)
    else:
        with tarfile.open(archive) as t:
            t.extractall(dest,filter="data")
def one(root,name):
    matches=[p for p in root.rglob(name) if p.is_file()]
    if len(matches)!=1:raise ValueError("Expected one "+name+" in "+str(root))
    return matches[0]
def bootstrap(jdk=None,jadx=None,sdk=None,need_erofs=True,erofs=None):
    CACHE.mkdir(exist_ok=True)
    system=platform.system()
    arch={"AMD64":"x86_64","arm64":"aarch64","ARM64":"aarch64"}.get(platform.machine(),platform.machine())
    exe=".exe" if system=="Windows" else ""
    host_key=system.lower()+"-"+arch
    jdk_cache=CACHE/"jdk"/host_key
    if jdk:
        java=Path(jdk)/"bin"/("java"+exe);keytool=java.with_name("keytool"+exe)
    else:
        j=shutil.which("java");k=shutil.which("keytool")
        if j and k:
            java,keytool=Path(j),Path(k)
        elif jdk_cache.exists():
            java=one(jdk_cache,"java"+exe);keytool=java.with_name("keytool"+exe)
        else:
            if OFFLINE:raise ValueError("Offline mode: JDK missing")
            osname={"Windows":"windows","Linux":"linux","Darwin":"mac"}[system]
            apiarch={"x86_64":"x64","aarch64":"aarch64"}[arch]
            req=urllib.request.Request("https://api.adoptium.net/v3/assets/latest/25/hotspot?architecture="+apiarch+"&image_type=jdk&os="+osname+"&vendor=eclipse",headers={"User-Agent":"OPCamera-build"})
            with urllib.request.urlopen(req,timeout=30) as resp:
                pkg=json.load(resp)[0]["binary"]["package"]
            ar=download(pkg["link"],CACHE/pkg["name"],pkg["checksum"])
            target=jdk_cache
            if not target.exists():unpack(ar,target)
            java=one(target,"java"+exe);keytool=java.with_name("keytool"+exe)
    java_version = run(java, "-version", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
    print(java_version, end="", flush=True)
    if jadx:
        smali=Path(jadx)
    else:
        ar=download("https://github.com/skylot/jadx/releases/download/v1.5.7/jadx-1.5.7.zip",CACHE/"jadx-1.5.7.zip",JADX_SHA)
        target=CACHE/"jadx"
        if not (target/"lib"/"jadx-1.5.7-all.jar").exists():unpack(ar,target)
        smali=one(target,"jadx-1.5.7-all.jar")
    if filehash(smali)!=SMALI_SHA:raise ValueError("Unexpected JADX/Smali JAR")
    if sdk:
        target=Path(sdk)
    else:
        host,sha1=SDK[system];name="build-tools_r36_"+host+".zip"
        ar=download("https://dl.google.com/android/repository/"+name,CACHE/name,sha1,"sha1")
        target=CACHE/"android-sdk"/host_key
        if not target.exists():unpack(ar,target)
    align=one(target,"zipalign"+exe);signer=one(target,"apksigner.jar")
    apksigner = [java]
    major = re.search(r'\bversion\s+"([0-9]+)', java_version)
    if major and int(major[1]) >= 24:
        # apksigner's bundled Conscrypt loads a native library on Java 24+.
        apksigner.append("--enable-native-access=ALL-UNNAMED")
    apksigner.extend(["-jar", signer])
    if system!="Windows":align.chmod(align.stat().st_mode|0o111)
    fsck=None
    if need_erofs:
        if erofs:fsck=Path(erofs)
        else:
            asset,h=EROFS[(system,arch)]
            name="erofs-tools-v1.9.4-gf36cadb5-261112-"+asset+".zip"
            ar=download("https://github.com/sekaiacg/erofs-tools/releases/download/v1.9.4-261112/"+name,CACHE/name,h)
            target=CACHE/"erofs"/host_key
            if not target.exists():unpack(ar,target)
            fsck=one(target,"dump.erofs"+exe)
        if system!="Windows":fsck.chmod(fsck.stat().st_mode|0o111)
        run(fsck,"-V")
    return dict(java=java,keytool=keytool,smali=smali,align=align,apksigner=apksigner,erofs=fsck)
