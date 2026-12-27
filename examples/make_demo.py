"""Construct original, minimal PDF fixtures without external dependencies."""
from pathlib import Path
import sys

def write_pdf(path, cases):
    objs = [b"", b""]
    def add(obj):
        objs.append(obj)
        return len(objs)
    pages=[]
    for case in cases:
        resources=b"<< >>"
        if case=="vector":
            draw=b"0.2 0.3 0.8 RG 3 w 20 30 m 150 100 l 250 60 l S"
        elif case=="raster":
            data=bytes([50,100,200,220,100,80,90,180,150,20,20,20])
            img=add(b"<< /Type /XObject /Subtype /Image /Width 2 /Height 2 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Length 12 >>\nstream\n"+data+b"\nendstream")
            resources=f"<< /XObject << /Im {img} 0 R >> >>".encode()
            draw=b"q 170 0 0 100 50 55 cm /Im Do Q"
        elif case=="faint":
            draw=b"0.99 g 65 35 160 100 re f"
        elif case=="sparse":
            draw=b"0 g 1 1 1 1 re f"
        elif case=="blank":
            draw=b""
        else:
            raise ValueError(case)
        stream=add(f"<< /Length {len(draw)} >>\nstream\n".encode()+draw+b"\nendstream")
        pages.append(add(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Resources ".encode()+resources+f" /Contents {stream} 0 R >>".encode()))
    objs[0]=b"<< /Type /Catalog /Pages 2 0 R >>"
    objs[1]=f"<< /Type /Pages /Count {len(pages)} /Kids [".encode()+b" ".join(f"{p} 0 R".encode() for p in pages)+b"] >>"
    buf=bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets=[0]
    for idx,obj in enumerate(objs,1):
        offsets.append(len(buf));buf.extend(f"{idx} 0 obj\n".encode()+obj+b"\nendobj\n")
    pos=len(buf);buf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:buf.extend(f"{offset:010d} 00000 n \n".encode())
    buf.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{pos}\n%%EOF\n".encode())
    path.write_bytes(buf)

if __name__=="__main__":
    write_pdf(Path(sys.argv[1]), ["vector","raster","blank","faint","sparse"])
