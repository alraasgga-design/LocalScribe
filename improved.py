from pathlib import Path
import sys
from pipeline import Lab as Base,clock,np,ThreadPoolExecutor
from predict import Rate,features

class Lab(Base):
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
        self.steps=[min(len(t)+1,l) for t,l in zip(tokens,limits)]
        return [self.tokenizer.decode(t,skip_special_tokens=False).split('<asr_text>')[-1].strip() for t in tokens]
    def stream(self,x,spans,mixed,parallel):
        if self.batch==1:
            yield from super().stream(x,spans,mixed,parallel)
            return
        self.seconds=self.gpu=self.overlap=0.
        b=self.batch
        predictor=Rate()
        total=len(spans)
        batches=(total+b-1)//b
        plan=[]
        start=0
        while start<total:
            end=min(total,start+(16 if start==0 else 96))
            plan.append(list(range(start,end)))
            start=end
        def prepare_window(indices):
            prompts,limits,t0,_=self.prepare(x,spans,indices,mixed)
            # The temporal mean and standard deviation exclude prompt text.
            items=[]
            for idx,p in zip(indices,prompts):
                a,z,who=spans[idx]
                frames=((z-a)//160)
                length=frames//100*13+(frames%100+7)//8
                assert length>0
                items.append(((z-a)/16000,who,features(p[self.lead:self.lead+length])))
            return prompts,limits,items,t0,clock()
        self.lead=len(self.tokenizer.encode('<|im_start|>system\n<|im_end|>\n<|im_start|>user\n<|audio_start|>',add_special_tokens=False).ids)
        done=slots=used=pre=padding=0
        times=[]
        cursor=0
        pending={}
        with ThreadPoolExecutor(max_workers=1) as pool:
            self.emit('status','첫 발언 묶음 준비 중…')
            future=pool.submit(prepare_window,plan[0]) if parallel else None
            for w,indices in enumerate(plan):
                prompts,limits,items,t0,t1=future.result() if parallel else prepare_window(indices)
                self.seconds+=t1-t0
                self.overlap+=sum(max(0,min(t1,e)-max(t0,s)) for s,e in times)
                times=[]
                future=pool.submit(prepare_window,plan[w+1]) if parallel and w+1<len(plan) else None
                predicted=predictor.predict(items)
                order=sorted(range(len(items)),key=lambda j:predicted[j])
                # Incomplete batches take the shortest utterances.
                missing=(-len(order))%b
                groups=[order[:b-missing]] if missing else []
                groups.extend(order[j:j+b] for j in range(b-missing if missing else 0,len(order),b))
                groups.sort(key=min)
                counts=[None]*len(items)
                for group in groups:
                    self.emit('status',f'예측 배치 {done+1}/{batches}  ·  발언 {len(group)}개')
                    batch=[prompts[j] for j in group]
                    span=b*max(map(len,batch))
                    pre+=span
                    padding+=span-sum(map(len,batch))
                    t=clock()
                    lines=self.generate(batch,[limits[j] for j in group])
                    e=clock()
                    times.append((t,e))
                    self.gpu+=e-t
                    slots+=b*max(self.steps)
                    used+=sum(self.steps)
                    done+=1
                    for j,text,c in zip(group,lines,self.steps,strict=True):
                        pending[indices[j]]=text
                        counts[j]=c
                        prompts[j]=None
                    while cursor in pending:
                        yield spans[cursor],pending.pop(cursor)
                        cursor+=1
                predictor.update(items,counts)
                if hasattr(self,'observer'):self.observer(indices,predicted,counts,groups)
            assert cursor==total and done==batches
        self.emit('note',f'생성 자리 낭비율 {(slots-used)/slots:.2%}  ·  {slots-used:,} / {slots:,}  ·  입력 패딩 {padding/pre:.2%}')
