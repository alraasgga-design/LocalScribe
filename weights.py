import numpy as np,struct,json
import os
f=open(os.getenv('LOCALSCRIBE_WEIGHTS','model/model.safetensors'),'rb')
meta=json.loads(f.read(struct.unpack('<Q',f.read(8))[0]))
offset=f.tell()
def tensor(name):
    spec=meta['thinker.'+name]
    assert spec['dtype']=='BF16'
    a,b=spec['data_offsets']
    f.seek(offset+a)
    out=np.empty((b-a)//2,np.float16)
    for i in range(0,len(out),2**22):
        part=out[i:i+2**22]
        part[:]=(np.fromfile(f,dtype=np.uint16,count=len(part)).astype(np.uint32)<<16).view(np.float32)
    return out.reshape(spec['shape'])
