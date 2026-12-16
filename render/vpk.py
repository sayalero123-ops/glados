import struct,sys,os
def indice(ruta):
    f=open(ruta,'rb'); sig,ver,tam=struct.unpack('<III',f.read(12)); assert sig==0x55aa1234
    cab=12 if ver==1 else 28; f.seek(cab); d=f.read(tam); i=0
    def s():
        nonlocal i; j=d.index(b'\0',i); r=d[i:j].decode('latin1'); i=j+1; return r
    while (ext:=s()):
        while (pa:=s()):
            while (no:=s()):
                crc,pre,arc,off,lon,_=struct.unpack_from('<IHHIIH',d,i); i+=18; pr=d[i:i+pre]; i+=pre
                yield f"{pa}/{no}.{ext}",(ruta,arc,off,lon,pr,cab+tam)
def leer(e):
    ruta,arc,off,lon,pr,base=e
    if not lon: return pr
    r=ruta if arc==0x7fff else ruta.replace('_dir.vpk',f'_{arc:03d}.vpk')
    with open(r,'rb') as f: f.seek(off+(base if arc==0x7fff else 0)); return pr+f.read(lon)
