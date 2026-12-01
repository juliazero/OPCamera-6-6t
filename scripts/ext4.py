"""Read-only, extent-based ext4 reader for sparse OTA partition access."""
import struct
from functools import lru_cache

def u16(b,o): return struct.unpack_from('<H',b,o)[0]
def u32(b,o): return struct.unpack_from('<I',b,o)[0]
def check(ok,msg):
    if not ok: raise ValueError(msg)

class Ext4:
    def __init__(self,part):
        self.part=part
        s=part.read(1024,1024)
        check(u16(s,56)==0xef53,'Not ext4')
        self.block=1024<<u32(s,24)
        self.ipg=u32(s,40)
        self.isize=u16(s,88)
        self.first=u32(s,20)
        self.descsize=max(32,u16(s,254)) if u32(s,96)&0x80 else 32
        self.inodes=u32(s,0)
        check(self.block in (1024,2048,4096) and self.ipg>0 and 128<=self.isize<=self.block,'Unsupported ext4 geometry')
        check(not u32(s,96)&0x10,'META_BG unsupported')
    def read_block(self,n):
        return self.part.read(n*self.block,self.block)
    @lru_cache(maxsize=1024)
    def inode(self,ino):
        check(1<=ino<=self.inodes,'Invalid inode')
        g,i=divmod(ino-1,self.ipg)
        gd=self.part.read((self.first+1)*self.block+g*self.descsize,self.descsize)
        table=u32(gd,8) | ((u32(gd,40)<<32) if self.descsize>=64 else 0)
        return self.part.read(table*self.block+i*self.isize,self.isize)
    def size(self,i):
        return u32(i,4)|(u32(i,108)<<32)
    def extents(self,b,depth=0):
        check(depth<=5 and u16(b,0)==0xf30a,'Invalid extent tree')
        n,level=u16(b,2),u16(b,6)
        check(12+n*12<=len(b),'Truncated extent tree')
        for i in range(n):
            off=12+i*12
            logical=u32(b,off)
            if level:
                p=u32(b,off+4)|(u16(b,off+8)<<32)
                yield from self.extents(self.read_block(p),depth+1)
            else:
                length=u16(b,off+4)
                p=u32(b,off+8)|(u16(b,off+6)<<32)
                yield logical,p,length if length<=32768 else length-32768,length>32768
    def read(self,ino,limit=256*1024*1024):
        i=self.inode(ino)
        size=self.size(i)
        check(size<=limit,'File exceeds extraction limit')
        check(u32(i,32)&0x80000,'Non-extent inode unsupported')
        out=bytearray(size)
        for logical,p,n,unwritten in self.extents(i[40:100]):
            off=logical*self.block
            length=min(n*self.block,size-off)
            if length>0 and not unwritten:out[off:off+length]=self.part.read(p*self.block,length)
        return bytes(out)
    def listdir(self,ino):
        check(u16(self.inode(ino),0)&0xf000==0x4000,'Not directory')
        b=self.read(ino,32*1024*1024)
        entries={}
        off=0
        while off<len(b):
            child=u32(b,off); rec=u16(b,off+4); n=b[off+6];typ=b[off+7]
            check(rec>=8 and off+rec<=len(b) and n<=rec-8,'Invalid directory entry')
            if child and n:
                name=b[off+8:off+8+n].decode('utf8')
                if name not in ('.','..'):entries[name]=(child,typ)
            off+=rec
        return entries
    def resolve(self,path):
        i=2
        for p in path.strip('/').split('/'):
            if not p:continue
            entries=self.listdir(i)
            if p not in entries:raise FileNotFoundError(path)
            i=entries[p][0]
        return i
