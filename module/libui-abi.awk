# Read a little-endian ARM32 ELF from "od -An -v -tu1".
# Only recognize the GraphicBuffer layout and Thumb code generation we audited.
# Do not execute code from the ROM or depend on a particular file hash.
function fail(msg) { print "libui ABI: " msg > "/dev/stderr"; failed=1; exit 1 }
function bit(x,n) { return int(x/(2^n))%2 }
function band(x,y,    v,p) {
    v=0; p=1
    while (x || y) { if (x%2 && y%2) v+=p; x=int(x/2); y=int(y/2); p*=2 }
    return v
}
function u8(o) { if(o<0 || o>=N) fail("out of bounds"); return B[o] }
function u16(o) { return u8(o)+256*u8(o+1) }
function u32(o) { return u16(o)+65536*u16(o+2) }
function range(o,n) { return o>=0 && n>=0 && o<=N && n<=N-o }
function str(o,end,    s,c,i) {
    if(o<0 || o>=end || end>N) fail("invalid string")
    s=""
    for(i=o;i<end && i-o<512;i++) { c=u8(i); if(!c) return s; s=s sprintf("%c",c) }
    fail("unterminated string")
}
function hx(s,    a,b) {
    a=index("0123456789abcdef",substr(s,1,1))-1
    b=index("0123456789abcdef",substr(s,2,1))-1
    if(a<0 || b<0) fail("invalid layout mask")
    return 16*a+b
}
function fileoff(va,len,    j,o) {
    for(j=1;j<sc;j++) if(st[j]==1 && bit(sf[j],2) && va>=sa[j] && va-sa[j]<=ss[j] && len<=ss[j]-(va-sa[j])) {
        o=so[j]+va-sa[j]; if(range(o,len)) return o
    }
    fail("invalid executable address")
}
function thumbtarget(va,kind,    o,h,l,s,j1,j2,i1,i2,d,pc) {
    o=fileoff(va,4);h=u16(o);l=u16(o+2)
    if(band(h,63488)!=61440) fail("unsupported Thumb branch")
    if(kind=="blx" && band(l,53249)!=49152) fail("expected BLX")
    if(kind=="bw" && band(l,53248)!=36864) fail("expected B.W")
    s=bit(h,10);j1=bit(l,13);j2=bit(l,11);i1=1-((j1+s)%2);i2=1-((j2+s)%2)
    d=s*16777216+i1*8388608+i2*4194304+(h%1024)*4096+(l%2048)*2
    if(s) d-=33554432
    pc=va+4; if(kind=="blx") pc=4*int(pc/4)
    return pc+d
}
function imm16(h,l) { return (h%16)*4096+bit(h,10)*2048+(int(l/4096)%8)*256+l%256 }
function thunk_target(va,    o,h,l,h2,l2,v) {
    o=fileoff(va,12);h=u16(o);l=u16(o+2);h2=u16(o+4);l2=u16(o+6)
    if(band(h,64496)!=62016 || band(h2,64496)!=62144 ||
       band(l,36608)!=3072 || band(l2,36608)!=3072 ||
       u16(o+8)!=17660 || u16(o+10)!=18272) fail("unrecognized sized-delete veneer")
    v=imm16(h,l)+65536*imm16(h2,l2)
    return (va+12+v)%4294967296
}
function pltname(va,    i,o,info,idx) {
    if(!plt || !rp || se[rp]!=8 || sl[rp]!=ds || ss[plt]!=32+16*(ss[rp]/8)) fail("unrecognized PLT layout")
    i=(va-sa[plt]-32)/16
    if(i<0 || i!=int(i) || i>=ss[rp]/8) fail("branch does not resolve to PLT")
    o=so[rp]+8*i; info=u32(o+4)
    if(info%256!=22) fail("expected ARM JUMP_SLOT")
    idx=int(info/256)
    if(idx>=ss[ds]/16) fail("invalid PLT symbol")
    return str(so[sl[ds]]+u32(so[ds]+16*idx),so[sl[ds]]+ss[sl[ds]])
}
function movimm(h,l,    imm,r,v) {
    # MOV.W r1, #modified-immediate, or MOVW r1, #imm16.
    if(band(h,64496)==62016 && band(l,36608)==256) return imm16(h,l)
    if(band(h,64511)!=61519 || band(l,36608)!=256) fail("unrecognized allocation immediate")
    imm=bit(h,10)*2048+(int(l/4096)%8)*256+l%256
    if(imm<1024) {
        v=imm%256;r=int(imm/256)
        if(r==0) return v
        if(r==1) return v*65537
        if(r==2) return v*16777472
        return v*16843009
    }
    r=int(imm/128);v=128+imm%128
    return int(v/(2^r))+(v%(2^r))*2^(32-r)
}
function load_layout(path,    line,a) {
    while((getline line < path)>0) {
        if(line ~ /^#/ || line=="") continue
        if(split(line,a," ")!=4 || a[2]<=0 || length(a[3])!=2*a[2] || length(a[4])!=2*a[2]) fail("invalid layout table")
        want[a[1]]=a[2]+0; mask[a[1]]=a[3]; code[a[1]]=a[4]
    }
    close(path)
    if(!("_ZN7android13GraphicBufferC1Ev" in want)) fail("layout table missing")
}
BEGIN {
    destructor="_ZN7android13GraphicBufferD0Ev"
    native="_ZNK7android13GraphicBuffer15getNativeBufferEv"
}
{
    for(i=1;i<=NF;i++) {
        if($i !~ /^[0-9]+$/ || $i>255 || N>=2097152) fail("invalid or oversized ELF")
        B[N++]=$i+0
    }
}
END {
    if(failed) exit 1
    if(N<52 || u32(0)!=1179403647 || u8(4)!=1 || u8(5)!=1 || u8(6)!=1 || u16(16)!=3 || u16(18)!=40 || u32(20)!=1 || u16(40)!=52 || u16(46)!=40) fail("expected ARM32 little-endian shared ELF")
    sh=u32(32);sc=u16(48);sn=u16(50)
    if(sc<2 || sc>4096 || sn<=0 || sn>=sc || !range(sh,40*sc)) fail("invalid section table")
    for(j=0;j<sc;j++) {
        o=sh+40*j; nn[j]=u32(o);st[j]=u32(o+4);sf[j]=u32(o+8);sa[j]=u32(o+12);so[j]=u32(o+16);ss[j]=u32(o+20);sl[j]=u32(o+24);se[j]=u32(o+36)
        if(st[j]!=8 && !range(so[j],ss[j])) fail("invalid section extent")
        if(st[j]==11) { if(ds) fail("duplicate dynsym");ds=j }
    }
    if(!ds || se[ds]!=16 || ss[ds]%16 || sl[ds]<=0 || sl[ds]>=sc || st[sl[ds]]!=3 || st[sn]!=3) fail("invalid dynamic symbols")
    for(j=1;j<sc;j++) {
        name=str(so[sn]+nn[j],so[sn]+ss[sn])
        if(name==".plt") plt=j
        if(name==".rel.plt") rp=j
    }
    # Select a verified layout from the actual deleting destructor.
    for(j=0;j<ss[ds]/16;j++) {
        o=so[ds]+16*j;idx=u16(o+14)
        if(!idx || idx>=sc) continue
        name=str(so[sl[ds]]+u32(o),so[sl[ds]]+ss[sl[ds]])
        if(name==destructor) {
            if(dtor_size) fail("duplicate deleting destructor")
            dtor_size=u32(o+8)
        }
    }
    if(dtor_size==22) load_layout(layout)
    else if(dtor_size==18) load_layout(layout15)
    else fail("unsupported deleting destructor size: " dtor_size)
    want[destructor]=dtor_size;want[native]=4
    for(j=0;j<ss[ds]/16;j++) {
        o=so[ds]+16*j;idx=u16(o+14)
        if(!idx || idx>=sc) continue
        name=str(so[sl[ds]]+u32(o),so[sl[ds]]+ss[sl[ds]])
        if(!(name in want)) continue
        if(seen[name]++ || u8(o+12)%16!=2 || (u8(o+13)%4)!=0 || u32(o+8)!=want[name] || u32(o+4)%2!=1) fail("unrecognized symbol: " name)
        va=u32(o+4)-1
        if(!bit(sf[idx],2) || va<sa[idx] || want[name]>ss[idx]-(va-sa[idx])) fail("invalid code symbol: " name)
        off[name]=fileoff(va,want[name]);addr[name]=va
    }
    for(name in want) if(!seen[name]) fail("missing symbol: " name)
    for(name in mask) for(j=0;j<want[name];j++) {
        if(band(u8(off[name]+j),hx(substr(mask[name],2*j+1,2)))!=hx(substr(code[name],2*j+1,2))) fail("unrecognized code layout: " name)
    }
    if(u32(off[native])!=1198534664) fail("native buffer offset differs from 8")
    o=off[destructor];va=addr[destructor]
    if(dtor_size==18) {
        # The audited older layout has an unsized deleting destructor.
        # libgui allocation sites independently establish sizeof=160.
        if(u32(o)!=1174713616 || u16(o+8)!=17952 || u32(o+10)!=1074849981) fail("unrecognized legacy deleting destructor")
        if(pltname(thumbtarget(va+4,"blx"))!="_ZN7android13GraphicBufferD1Ev") fail("unexpected destructor target")
        if(pltname(thunk_target(thumbtarget(va+14,"bw")))!="_ZdlPv") fail("unexpected unsized-delete target")
        print 160
        exit
    }
    if(u32(o)!=1174713616 || u16(o+8)!=17952 || u32(o+14)!=1074849981) fail("unrecognized deleting destructor")
    if(pltname(thumbtarget(va+4,"blx"))!="_ZN7android13GraphicBufferD1Ev") fail("unexpected destructor target")
    dest=thumbtarget(va+18,"bw")
    if(pltname(thunk_target(dest))!="_ZdlPvj") fail("unexpected sized-delete target")
    size=movimm(u16(o+10),u16(o+12))
    # The audited constructor writes through 1780; only an extension of the
    # proven layout is supported. A smaller/unaligned/implausible size is unsafe.
    if(size<1784 || size>4096 || size%4) fail("unsupported GraphicBuffer allocation: " size)
    print size
}
