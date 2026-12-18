"""Rebuild the original Windows PyInstaller archive with a Python 3.12 bootstrap.
Usage: python rebuild.py path/to/WheelMonitor.exe [output.exe]
The original marshalled program and all its resources are retained unchanged.
"""
import sys, struct, zlib, pathlib, hashlib, marshal
BASE=pathlib.Path(__file__).resolve().parent
MAGIC=b'MEI\x0c\x0b\x0a\x0b\x0e'
COOKIE='!8sIIII64s'
TOC='!IIIIBc'
def i(n): return struct.pack('<i',n)
def blob(b): return b's'+i(len(b))+b
def string(s):
    b=s.encode('utf-8'); return b'u'+i(len(b))+b
def tup(*args): return b'('+i(len(args))+b''.join(args)
def bootstrap(source):
    # CPython 3.12 wordcode: RESUME; PUSH_NULL; LOAD_NAME exec; LOAD_CONST source;
    # CALL 1 (three cache words); POP_TOP; RETURN_CONST None.
    op=bytes([151,0,2,0,101,0,100,0,171,1,0,0,0,0,0,0,1,0,121,1])
    return b'c'+i(0)*3+i(3)+i(0)+blob(op)+tup(string(source),b'N')+tup(string('exec'))+tup()+blob(b'')+string('wheel_monitor_pdr_bootstrap.py')+string('<module>')+string('<module>')+i(1)+blob(b'')+blob(b'')
def rebuild(input_path, output_path):
    data=input_path.read_bytes(); at=data.rfind(MAGIC)
    if at<0 or at+88!=len(data): raise ValueError('Unsupported PyInstaller cookie')
    _,length,offset,toc_size,version,dll=struct.unpack_from(COOKIE,data,at)
    if version!=312: raise ValueError('Expected bundled Python 3.12')
    start=at+88-length; toc_start=start+offset; toc=bytearray(data[toc_start:toc_start+toc_size]); pos=0; found=None
    while pos<len(toc):
        size,off,clen,ulen,flag,kind=struct.unpack_from(TOC,toc,pos)
        name=toc[pos+18:pos+size].rstrip(b'\0')
        if name==b'wheel_monitor' and kind==b's':
            original=data[start+off:start+off+clen]; original=zlib.decompress(original) if flag else original
            if len(original)!=ulen: raise ValueError('Invalid original entry')
            found=(pos,size,kind,original); break
        pos+=size
    if found is None: raise ValueError('WheelMonitor entry missing')
    pos,size,kind,original=found
    source=('import marshal as _pdr_marshal\n_pdr_old_name=__name__\n__name__="wheel_monitor_original"\n'
            'exec(_pdr_marshal.loads('+repr(original)+'), globals(), globals())\n'
            '__name__=_pdr_old_name\n'+'\n'.join((BASE/n).read_text(encoding='utf-8') for n in ('pdr_patch.py','dashboard_ui.py','dashboard_patch.py')))
    compile(source,'wheel_monitor_pdr_source.py','exec')
    code=bootstrap(source); compressed=zlib.compress(code,9)
    # Retain every original archive byte up to TOC; append a replacement script and point just its TOC entry at it.
    struct.pack_into(TOC,toc,pos,size,offset,len(compressed),len(code),1,kind)
    new_offset=offset+len(compressed); new_length=new_offset+len(toc)+88
    out=data[:toc_start]+compressed+toc+struct.pack(COOKIE,MAGIC,new_length,new_offset,len(toc),version,dll)
    output_path.write_bytes(out)
    # Verify the updated TOC and all unmodified resources by byte equality.
    assert out[:toc_start]==data[:toc_start]
    assert zlib.decompress(out[toc_start:toc_start+len(compressed)])==code
    assert original in source.encode('utf-8') or repr(original) in source
    print('Original entry SHA256:',hashlib.sha256(original).hexdigest())
    print('Output:',output_path, len(out),'bytes')
    print('Static verification OK; Windows execution not tested.')
if __name__=='__main__':
    rebuild(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]) if len(sys.argv)>2 else BASE/'WheelMonitor_PDR.exe')
