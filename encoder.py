from weights import tensor
import openvino as ov,openvino.opset13 as op,numpy as np
def w(k):return op.convert(op.constant(tensor('audio_tower.'+key+k)),'f32')
def lin(x,k):return op.matmul(x,w(k+'.weight'),False,True)+w(k+'.bias')
def norm(x,k):return op.mvn(x,op.constant(np.array([-1],np.int32)),True,1e-5,'inside_sqrt')*w(k+'.weight')+w(k+'.bias')
def gelu(x):return op.gelu(x,'erf')
key=''
feat=op.parameter([8,1,128,100],np.float32,name='features')
mask=op.parameter([1,1,104,104],np.float32,name='mask')
x=feat
for i in range(1,4):
    k=f'conv2d{i}'
    x=gelu(op.convolution(x,w(k+'.weight'),[2,2],[1,1],[1,1],[1,1])+op.reshape(w(k+'.bias'),[1,480,1,1],False))
x=op.reshape(op.transpose(x,[0,3,1,2]),[8,13,7680],False)
a=np.arange(13)[:,None]*np.exp(-np.log(10000)*np.arange(512)/511)
x=op.matmul(x,w('conv_out.weight'),False,True)+op.constant(np.concatenate([np.sin(a),np.cos(a)],1).astype('f'))
x=op.reshape(x,[1,104,1024],False)
for i in range(24):
    key=f'layers.{i}.'
    h=norm(x,'self_attn_layer_norm')
    q,k,v=[op.transpose(op.reshape(lin(h,'self_attn.'+t+'_proj'),[1,104,16,64],False),[0,2,1,3]) for t in 'qkv']
    z=op.scaled_dot_product_attention(q,k,v,mask)
    x=x+lin(op.reshape(op.transpose(z,[0,2,1,3]),[1,104,1024],False),'self_attn.out_proj')
    x=x+lin(gelu(lin(norm(x,'final_layer_norm'),'fc1')),'fc2')
key=''
x=lin(gelu(lin(norm(x,'ln_post'),'proj1')),'proj2')
ov.save_model(ov.Model([x],[feat,mask]),'encoder.xml',compress_to_fp16=False)
