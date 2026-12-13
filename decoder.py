import numpy as np,openvino as ov,openvino.opset13 as op
from openvino._offline_transformations import apply_make_stateful_transformation
from weights import tensor
def w(key):
    name='lm_head' if key=='embed_tokens' else 'model.'+prefix+key
    return op.convert(op.constant(tensor(name+'.weight')),'f32')
def lin(x,key):return op.matmul(x,w(key),False,True)
def norm(x,key):
    return (x*op.power(op.reduce_mean(x*x,[-1],True)+op.constant(np.float32(1e-6)),np.float32(-0.5)))*w(key)
def shape(x,d):return op.reshape(x,np.array(d,np.int64),False)
def rot(x,c,s):
    a=op.split(x,np.int64(3),2)
    return x*c+op.concat([op.negative(a.output(1)),a.output(0)],3)*s
np.save('emb.npy',tensor('model.embed_tokens.weight'))
params=[];states=[];pairs={}
def param(name,d):
    p=op.parameter(d,np.float32,name=name)
    p.output(0).get_tensor().set_names({name})
    params.append(p)
    return p
def cache(x,name):
    old=param(name,[1,8,-1,128])
    new=op.concat([old,x],2)
    new.output(0).get_tensor().set_names({'out'+name})
    states.append(new)
    pairs[name]='out'+name
    return shape(op.broadcast(op.unsqueeze(new,[2]),op.concat([op.constant(np.array([1,8,2],np.int64)),op.gather(op.shape_of(new),np.array([2,3],np.int64),np.int64(0))],0)),[1,16,-1,128])
h=param('emb',[1,-1,2048])
pos=[[param(k+t,[1,1,-1,128]) for t in ['cos','sin']] for k in ['full']]
masks=[param(k,[1,1,-1,-1]) for k in ['mask']]
for i in range(28):
    print(i)
    prefix=f'layers.{i}.'
    a=norm(h,'input_layernorm')
    local=0
    def project(key,heads):
        x=shape(lin(a,'self_attn.'+key+'_proj'),[1,-1,heads,128])
        if key!='v':x=norm(x,'self_attn.'+key+'_norm')
        x=op.transpose(x,[0,2,1,3])
        return x if key=='v' else rot(x,*pos[local])
    q=project('q',16)
    k=cache(project('k',8),'k'+str(i))
    v=cache(project('v',8),'v'+str(i))
    att=op.scaled_dot_product_attention(q,k,v,masks[local])
    h=h+lin(shape(op.transpose(att,[0,2,1,3]),[1,-1,2048]),'self_attn.o_proj')
    b=norm(h,'post_attention_layernorm')
    h=h+lin(op.swish(lin(b,'mlp.gate_proj'))*lin(b,'mlp.up_proj'),'mlp.down_proj')
prefix=''
out=lin(norm(op.gather(h,np.array([-1],np.int64),np.int64(1)),'norm'),'embed_tokens')
model=ov.Model([out]+states,params)
apply_make_stateful_transformation(model,pairs)
ov.save_model(model,'decoder.xml',compress_to_fp16=False)
print('saved')
