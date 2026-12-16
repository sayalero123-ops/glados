import struct,io
from PIL import Image
def abrir(r):
    b=open(r,'rb').read(); hs=struct.unpack_from('<I',b,12)[0]; w,h=struct.unpack_from('<HH',b,16); fmt=struct.unpack_from('<I',b,52)[0]
    cc={13:b'DXT1',20:b'DXT1',14:b'DXT3',15:b'DXT5'}.get(fmt)
    if cc:
        n=max(1,(w+3)//4)*max(1,(h+3)//4)*(8 if cc==b'DXT1' else 16)
        dds=struct.pack('<4s7I44x',b'DDS ',124,0x81007,h,w,n,0,0)+struct.pack('<2I4s5I',32,4,cc,0,0,0,0,0)+struct.pack('<5I',0x1000,0,0,0,0)
        return Image.open(io.BytesIO(dds+b[-n:])).convert('RGBA')
    bpp={0:4,12:4,2:3,3:3}[fmt]; return Image.frombytes('RGBA' if bpp==4 else 'RGB',(w,h),b[-w*h*bpp:],'raw',{0:'RGBA',12:'BGRA',2:'RGB',3:'BGR'}[fmt])
