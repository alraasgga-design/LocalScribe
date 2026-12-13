import os,time
from pathlib import Path
import numpy as np
import openvino as ov
from tokenizers import Tokenizer
from faster_whisper.feature_extractor import FeatureExtractor
from locations import MODEL as ROOT
class Qwen:
    def __init__(self,device,emit):
        self.emit=emit
        self.core=ov.Core()
        def compile(name,dev):
            emit('status',f'{dev} 모델 준비 중…')
            cm=self.core.compile_model(str(ROOT/name),dev,{'CACHE_DIR':str(ROOT/'cache')})
            active=cm.get_property('EXECUTION_DEVICES')
            if not any(d.startswith(dev) for d in active):raise RuntimeError(str(active))
            emit('note',('음성 인코딩' if name.startswith('encoder') else '문장 생성')+'  ·  '+', '.join(active))
            return cm
        self.encoder=compile('encoder.xml',device)
        self.decoder=compile('decoder.xml','GPU')
        self.req=self.decoder.create_infer_request()
        self.emb=np.load(ROOT/'emb.npy',mmap_mode='r')
        self.tokenizer=Tokenizer.from_file(str(ROOT/'model/tokenizer.json'))
        self.extract=FeatureExtractor(feature_size=128)
        angles=np.arange(4096)[:,None]*1000000.**(-np.arange(64)/64)
        angles=np.tile(angles,(1,2)).astype('f')
        self.cos=np.cos(angles)
        self.sin=np.sin(angles)
    def encode(self,clip):
        features=self.extract(clip,padding=0)
        frames=features.shape[-1]
        parts=[]
        for start in range(0,frames,800):
            m=features[:,start:start+800]
            n=m.shape[1]
            tokens=(n//100)*13+(n%100+7)//8
            data=np.zeros((128,800),'f')
            data[:,:n]=m
            data=np.ascontiguousarray(data.reshape(128,8,100).transpose(1,0,2)[:,None])
            mask=np.zeros((1,1,104,104),'f')
            mask[:,:,:,tokens:]=-10000
            y=self.encoder([data,mask])[0][0,:tokens]
            if not np.isfinite(y).all():raise RuntimeError('음성 인코더 출력 오류')
            parts.append(y.copy())
        return np.concatenate(parts,axis=0)
    def recognize(self,clip,mixed):
        t=time.perf_counter()
        audio=self.encode(clip)
        self.seconds+=time.perf_counter()-t
        lead='<|im_start|>system\n<|im_end|>\n<|im_start|>user\n<|audio_start|>'
        tail='<|audio_end|><|im_end|>\n<|im_start|>assistant\n'
        if not mixed:tail+='language Korean<asr_text>'
        def embed(text):
            return self.emb[self.tokenizer.encode(text,add_special_tokens=False).ids]
        x=np.concatenate([embed(lead),audio,embed(tail)]).astype('f')
        self.req.reset_state()
        start=0
        tokens=[]
        limit=max(96,int(len(clip)/16000*17)+48)
        for i in range(limit):
            end=start+len(x)
            mask=np.where(np.arange(end)>np.arange(start,end)[:,None],-10000,0).astype('f')
            args=dict(emb=x[None],mask=mask[None,None],fullcos=self.cos[None,None,start:end],fullsin=self.sin[None,None,start:end])
            logits=self.req.infer(args,share_outputs=True)[0].ravel()
            if not np.isfinite(logits).all():raise RuntimeError('문장 생성 GPU 출력 오류')
            token=int(logits.argmax())
            if token in (151645,151643):break
            tokens.append(token)
            start=end
            x=self.emb[token:token+1].astype('f')
        else:self.emit('note','생성 길이 제한에 도달했습니다. 해당 구간을 확인하세요.')
        text=self.tokenizer.decode(tokens,skip_special_tokens=False)
        return text.split('<asr_text>')[-1].strip()
