import openvino as ov,numpy as np
from pathlib import Path
from locations import CACHE as ROOT
from locations import MODEL
def graph(core,b):
    m=core.read_model(MODEL/'decoder.xml')
    if b==1:return m
    assert b in (2,4,8)
    for p in m.get_parameters():
        s=p.get_partial_shape()
        s[0]=b
        p.set_partial_shape(s)
    for v in m.get_variables():
        i=v.get_info()
        i.data_shape=ov.PartialShape([b,8,-1,128])
        v.update(i)
    count=0
    for n in m.get_ops():
        if n.get_type_name()!='Constant' or n.data.size not in (3,4):continue
        a=n.data.copy()
        if a[0]!=1:continue
        assert a.tolist() in [[1,-1,2048],[1,-1,8,128],[1,-1,16,128],[1,16,-1,128],[1,8,2]]
        a[0]=b
        n.output(0).replace(ov.opset13.constant(a).output(0))
        count+=1
    assert count==224,count
    m.validate_nodes_and_infer_types()
    assert m.output().partial_shape[0].get_length()==b
    return m
def compile_gpu(core,b):
    return core.compile_model(graph(core,b),'GPU',{'CACHE_DIR':str(ROOT/'cache'/str(b)),'INFERENCE_PRECISION_HINT':ov.Type.f16})
