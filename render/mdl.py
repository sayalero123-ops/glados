import struct,numpy as np
from pathlib import Path
R=Path('mod/models')
def cstr(b,o): return b[o:b.index(b'\0',o)].decode('latin1')
def qmat(q):
    x,y,z,w=q; return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def huesos(m):
    n,o=struct.unpack_from('<ii',m,156); L=[]
    for i in range(n):
        b=o+i*216; nom=cstr(m,b+struct.unpack_from('<i',m,b)[0]); par=struct.unpack_from('<i',m,b+4)[0]
        pos=np.array(struct.unpack_from('<3f',m,b+32)); q=struct.unpack_from('<4f',m,b+44)
        p2b=np.vstack([np.array(struct.unpack_from('<12f',m,b+96)).reshape(3,4),[0,0,0,1]])
        M=np.eye(4); M[:3,:3]=qmat(q); M[:3,3]=pos
        L.append(dict(nombre=nom,padre=par,pos=pos,q=q,p2b=p2b,M=M if par<0 else L[par]['M']@M))
    return L
def cargar(ruta):
    """vértices, normales, uv, pesos, huesos por vértice, lista de (material, triángulos)"""
    m=(R/(ruta+'.mdl')).read_bytes(); v=(R/(ruta+'.vvd')).read_bytes(); x=(R/(ruta+'.dx90.vtx')).read_bytes()
    H=huesos(m)
    nt,ot,nd,od=struct.unpack_from('<4i',m,204); tex=[cstr(m,ot+i*64+struct.unpack_from('<i',m,ot+i*64)[0]) for i in range(nt)]
    dirs=[cstr(m,struct.unpack_from('<i',m,od+4*i)[0]) for i in range(nd)]
    nref,nfam,osk=struct.unpack_from('<3i',m,220); skin=struct.unpack_from('<%dh'%nref,m,osk)
    nf,of,ov=struct.unpack_from('<i',v,48)[0],struct.unpack_from('<i',v,52)[0],struct.unpack_from('<i',v,56)[0]
    nl=struct.unpack_from('<i',v,16)[0]
    dt=np.dtype([('w','<3f4'),('b','u1',3),('n','u1'),('p','<3f4'),('no','<3f4'),('uv','<2f4')])
    raw=np.frombuffer(v,dt,nl,ov)
    if nf:
        out=[struct.unpack_from('<3i',v,of+12*i) for i in range(nf)]
        V=np.concatenate([raw[o:o+c] for l,o,c in out if l>=0])
    else: V=raw
    mallas=[]
    nbp,obp=struct.unpack_from('<ii',m,232); xbp,xob=struct.unpack_from('<ii',x,28)
    for bp in range(nbp):
        b=obp+bp*16; _,nm,_,om=struct.unpack_from('<4i',m,b); xb=xob+bp*8; xom=xb+struct.unpack_from('<ii',x,xb)[1]
        for mo in range(min(nm,1)):
            o=b+om+mo*148; nme,ome=struct.unpack_from('<ii',m,o+72); base=struct.unpack_from('<i',m,o+84)[0]//48
            xm=xom+mo*8; xl=xm+struct.unpack_from('<ii',x,xm)[1]; xme0=xl+struct.unpack_from('<ii',x,xl)[1]
            for k in range(nme):
                q=o+ome+k*116; mat=struct.unpack_from('<i',m,q)[0]; vo=struct.unpack_from('<i',m,q+12)[0]
                xq=xme0+k*9; nsg,osg=struct.unpack_from('<ii',x,xq); T=[]
                for s in range(nsg):
                    for tam in (33,):
                        g=xq+osg+s*tam; nv,ovg,ni,oi,ns,os_=struct.unpack_from('<6i',x,g)
                    ids=np.array([struct.unpack_from('<H',x,g+ovg+a*9+4)[0] for a in range(nv)])
                    idx=np.frombuffer(x,'<u2',ni,g+oi)
                    for a in range(ns):
                        st=g+os_+a*35; n_i,o_i=struct.unpack_from('<ii',x,st)
                        T.append(ids[idx[o_i:o_i+n_i]].reshape(-1,3))
                if T: mallas.append((tex[skin[mat]],np.concatenate(T)+vo+base))
    return dict(V=V,H=H,mallas=mallas,dirs=dirs,tex=tex,ver=struct.unpack_from('<i',m,4)[0])
if __name__=='__main__':
    import sys
    for r in sys.argv[1:]:
        try:
            d=cargar(r); P=d['V']['p']; print(r,'v',d['ver'],'verts',len(P),P.min(0).round(),P.max(0).round(),[(a,len(t),int(t.max())) for a,t in d['mallas']],d['dirs'],len(d['H']),[h['nombre'] for h in d['H']][:14])
        except Exception as e: print(r,'ERROR',repr(e))
