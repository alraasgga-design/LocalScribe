import time,sys
from concurrent.futures import ThreadPoolExecutor
from graph import MODEL,ROOT,compile_gpu
from asr import Qwen,FeatureExtractor,Tokenizer,np,ov
clock=time.perf_counter
class Lab(Qwen):
    def __init__(self,device,emit,batch):
        self.emit=emit
        self.batch=batch
        self.core=ov.Core()
        emit('status','음성 인코더 준비 중…')
        self.encoder=self.core.compile_model(str(MODEL/'encoder.xml'),device,{'CACHE_DIR':str(ROOT/'encoder-cache')})
        emit('status',f'GPU 배치 {batch} 준비 중… 첫 실행은 시간이 걸립니다.')
        self.decoder=compile_gpu(self.core,batch)
        for cm,dev,label in [(self.encoder,device,'음성 인코딩'),(self.decoder,'GPU','문장 생성')]:
            active=cm.get_property('EXECUTION_DEVICES')
            if not any(d.split('.')[0]==dev for d in active):raise RuntimeError(str(active))
            emit('note',label+'  ·  '+', '.join(active))
        self.req=self.decoder.create_infer_request()
        self.emb=np.load(MODEL/'emb.npy',mmap_mode='r')
        self.tokenizer=Tokenizer.from_file(str(MODEL/'model/tokenizer.json'))
        self.extract=FeatureExtractor(feature_size=128)
        angles=np.tile(np.arange(4096)[:,None]*1000000.**(-np.arange(64)/64),(1,2)).astype('f')
        self.cos=np.cos(angles)
        self.sin=np.sin(angles)
    def prepare(self,x,spans,indices,mixed):
        t=clock()
        def embed(text):return self.emb[self.tokenizer.encode(text,add_special_tokens=False).ids]
        lead=embed('<|im_start|>system\n<|im_end|>\n<|im_start|>user\n<|audio_start|>')
        tail=embed('<|audio_end|><|im_end|>\n<|im_start|>assistant\n'+('' if mixed else 'language Korean<asr_text>'))
        prompts=[]
        limits=[]
        for idx in indices:
            a,b,_=spans[idx]
            prompts.append(np.concatenate([lead,self.encode(x[a:b]),tail]).astype('f'))
            limits.append(max(96,int((b-a)/16000*17)+48))
        return prompts,limits,t,clock()
    def generate(self,prompts,limits):
        batch=self.batch
        n=len(prompts)
        width=max(map(len,prompts))
        pads=np.array([width-len(p) for p in prompts]+[0]*(batch-n))
        data=np.zeros((batch,width,2048),'f')
        for j,p in enumerate(prompts):data[j,pads[j]:]=p
        tokens=[[] for p in prompts]
        active=set(range(n))
        start=0
        self.req.reset_state()
        while active:
            end=start+data.shape[1]
            q=np.arange(start,end)
            k=np.arange(end)
            pos=np.maximum(0,q[None,:]-pads[:,None])
            allowed=(k[None,:]>=pads[:,None])[:,None,:] & (k<=q[:,None])[None]
            if not start:allowed[:,q,q]=True
            args=dict(emb=data,mask=np.where(allowed[:,None],0,-10000).astype('f'),fullcos=self.cos[pos][:,None],fullsin=self.sin[pos][:,None])
            logits=self.req.infer(args,share_inputs=True,share_outputs=True)[0][:,0,:]
            ids=np.argmax(logits,axis=1)
            for j in tuple(active):
                if not np.isfinite(logits[j]).all():raise RuntimeError('GPU 출력 오류')
                token=int(ids[j])
                if token in (151645,151643):
                    active.remove(j)
                else:
                    tokens[j].append(token)
                    if len(tokens[j])>=limits[j]:
                        self.emit('note','출력 길이 제한에 도달했습니다. 해당 구간을 확인하세요.')
                        active.remove(j)
            start=end
            if active:data=self.emb[ids].astype('f')[:,None,:].copy()
        return [self.tokenizer.decode(t,skip_special_tokens=False).split('<asr_text>')[-1].strip() for t in tokens]
    def stream(self,x,spans,mixed,parallel):
        self.seconds=self.gpu=self.overlap=0.
        b=self.batch
        # Bound buffering, group similar lengths, then restore chronological order.
        groups=[]
        window=6*b if b>1 else 1
        for i in range(0,len(spans),window):
            order=sorted(range(i,min(len(spans),i+window)),key=lambda j:spans[j][1]-spans[j][0])
            groups.extend(order[k:k+b] for k in range(0,len(order),b))
        pending={}
        cursor=0
        prev=(0,0)
        with ThreadPoolExecutor(max_workers=1) as pool:
            def submit(k):return pool.submit(self.prepare,x,spans,groups[k],mixed)
            future=submit(0) if parallel else None
            for k,group in enumerate(groups):
                self.emit('status',f'GPU 배치 {k+1}/{len(groups)}  ·  발언 {len(group)}개')
                prompts,limits,t0,t1=future.result() if parallel else self.prepare(x,spans,group,mixed)
                self.seconds+=t1-t0
                self.overlap+=max(0,min(t1,prev[1])-max(t0,prev[0]))
                if parallel and k+1<len(groups):future=submit(k+1)
                t=clock()
                texts=self.generate(prompts,limits)
                prev=t,clock()
                self.gpu+=prev[1]-t
                pending.update(zip(group,texts,strict=True))
                while cursor in pending:
                    yield spans[cursor],pending.pop(cursor)
                    cursor+=1
        assert cursor==len(spans)
