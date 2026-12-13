from pathlib import Path
from types import SimpleNamespace
from functools import lru_cache
import numpy as np
import sherpa_onnx as so
import kaldi_native_fbank as knf
import openvino as ov

from locations import SPEAKER as ROOT, CACHE

@lru_cache(maxsize=1)
def models(device):
    core=ov.Core()
    nets=[]
    for path,shape in [('speaker.onnx',[1,300,80]),('sherpa-onnx-pyannote-segmentation-3-0/model.onnx',[1,1,160000])]:
        m=core.read_model(ROOT/path)
        m.reshape(shape)
        options={'CACHE_DIR':str(CACHE/'ov-cache'),'PERFORMANCE_HINT':'LATENCY'}
        if device=='GPU':options['INFERENCE_PRECISION_HINT']=ov.Type.f32
        net=core.compile_model(m,device,options)
        if not all(d.split('.')[0]==device for d in net.get_property('EXECUTION_DEVICES')):
            raise RuntimeError('화자 분석 장치 확인 실패')
        nets.append(net)
    return nets

def vector(samples,net):
    opt=knf.FbankOptions()
    opt.frame_opts.dither=0
    opt.mel_opts.num_bins=80
    bank=knf.OnlineFbank(opt)
    bank.accept_waveform(16000,samples.tolist())
    bank.input_finished()
    feats=np.stack([bank.get_frame(i) for i in range(bank.num_frames_ready)])
    feats-=feats.mean(axis=0)
    vectors=[]
    for start in range(0,len(feats),300):
        if start and len(feats)-start<80:break
        part=feats[start:start+300]
        v=net([np.resize(part,(1,300,80))])[0].reshape(-1)
        vectors.append(v/max(np.linalg.norm(v),1e-8))
    return np.mean(vectors,axis=0)

def extract(audio,device,emit=None):
    if emit:emit('status',f'{device} 화자 모델 준비 중…')
    embed,segment=models(device)
    if emit:emit('note','화자 구간 및 목소리 분석  '+', '.join(segment.get_property('EXECUTION_DEVICES')))
    vectors=[]; ranges=[]
    for pos in range(0,len(audio),80000):
        # Use five seconds from the centre of each ten-second window.
        origin=pos-40000
        chunk=np.zeros(160000,dtype=np.float32)
        lo=max(0,origin);hi=min(len(audio),origin+160000)
        chunk[lo-origin:hi-origin]=audio[lo:hi]
        logits=segment([chunk[None,None,:]])[0][0]
        if not np.isfinite(logits).all():raise ValueError('화자 분석 수치 오류')
        classes=logits.argmax(axis=-1)
        for speaker in (1,2,3):
            edges=np.flatnonzero(np.diff(np.r_[0,(classes==speaker).astype(int),0]))
            spans=[]
            for left,right in edges.reshape(-1,2):
                a=max(lo,origin+int(left*160000/len(classes)))
                b=min(hi,origin+int(right*160000/len(classes)))
                if b-a<640:continue
                if spans and a-spans[-1][1]<2400:
                    spans[-1]=(spans[-1][0],b)
                else:spans.append((a,b))
            parts=[(max(a,pos),min(b,pos+80000)) for a,b in spans if min(pos+80000,b)-max(pos,a)>480]
            if not parts or sum(b-a for a,b in spans)<4000:continue
            ranges.extend((a,b,pos,speaker) for a,b in parts)
        if emit:emit('status',f'{device} 발언 구간 분석  {min(1,(pos+80000)/len(audio)):.0%}')
    joined=[]
    for a,b,pos,speaker in sorted(ranges):
        if joined and a-joined[-1][1]<1280 and pos!=joined[-1][2] and b-joined[-1][0]<480000:
            joined[-1]=(joined[-1][0],b,pos,speaker)
        else:joined.append((a,b,pos,speaker))
    ranges=[]
    for i,(a,b,_,_) in enumerate(joined):
        if emit:emit('status',f'{device} 목소리 비교  {i+1}/{len(joined)}')
        if b-a<4000:continue
        ranges.append((a,b,len(vectors)))
        vectors.append(vector(audio[a:b],embed))
    if not vectors: raise ValueError('구분할 수 있는 발언이 없습니다.')
    return np.array(ranges)[:,:2]/16000,np.stack(vectors)
