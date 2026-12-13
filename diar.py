from extract import extract,np,so
from bisect import bisect_right
def cluster(x,threshold,count=-1):
    if count==1 or len(x)==1:return np.zeros(len(x),dtype=int)
    if count==len(x):return np.arange(count)
    return np.array(so.FastClustering(so.FastClusteringConfig(num_clusters=count,threshold=threshold))(np.ascontiguousarray(x)),dtype=int)

class Voices:
    def __init__(self,x,device,emit=None):
        self.r,self.v=extract(x,device,emit)
        self.d=self.r[:,1]-self.r[:,0]
        if not np.isfinite(self.v).all():raise ValueError('목소리 분석 오류')
        self.unit=self.v/np.maximum(np.linalg.norm(self.v,axis=1,keepdims=True),1e-7)
        self.long=sum(self.d>=3)>=25
        self.cache=None
    def group(self,count=-1):
        if count<0 and self.cache is not None:return self.cache
        if count>len(self.d):raise ValueError(f'확인한 음성 구간이 {len(self.d)}개라 더 많은 인원으로 나눌 수 없습니다.')
        anchor=np.where(self.d>=(3 if self.long else 1.5))[0]
        if len(anchor)<2 or count>len(anchor):anchor=np.arange(len(self.d))
        def split(t):
            y=cluster(self.v[anchor],t,count)
            groups=[anchor[y==i] for i in np.unique(y)]
            if count<0 and self.long:
                keep=[g for g in groups if len(g)>=2 and self.d[g].sum()>=min(12,self.d.sum()*.004)]
                groups=keep or [max(groups,key=lambda g:self.d[g].sum())]
            return groups
        tests=[.74,.78,.80,.83,.86] if self.long else [.55,.58,.60,.62,.65]
        attempts=[split(t) for t in (tests if count<0 else [.5])]
        votes=[len(g) for g in attempts]
        best=int(np.median(votes))
        groups=min(enumerate(attempts),key=lambda p:(abs(len(p[1])-best),abs(p[0]-len(votes)//2)))[1]
        centers=np.stack([np.average(self.unit[g],axis=0,weights=np.minimum(6,self.d[g])) for g in groups])
        centers/=np.maximum(np.linalg.norm(centers,axis=1,keepdims=True),1e-7)
        sims=self.unit@centers.T
        ids=sims.argmax(axis=1)
        for i,g in enumerate(groups):ids[g]=i
        mapping={}
        turns=[]
        for (a,b),i in zip(self.r,ids):
            who=mapping.setdefault(i,str(len(mapping)+1))
            if turns and turns[-1][2]==who and a-turns[-1][1]<.4:turns[-1][1]=float(b)
            else:turns.append([float(a),float(b),who])
        profiles=[]
        for i,who in mapping.items():
            take=np.where(ids==i)[0]
            top=sorted(take,key=lambda j:float(sims[j,i])+.07*min(5,self.d[j]),reverse=True)
            demo=[top[0]]
            if len(top)>1:demo.append(next((j for j in top[1:] if abs(self.r[j,0]-self.r[top[0],0])>10),top[1]))
            clips=[]
            for j in demo:
                a,b=self.r[j]
                a+=max(0,(b-a-7)/2)
                clips.append([float(a),float(min(b,a+7))])
            profiles.append(dict(id=who,seconds=float(self.d[take].sum()),clips=clips))
        result=dict(profiles=profiles,votes=votes,turns=turns,count=count)
        if count<0:self.cache=result
        return result
def labeler(turns,tags):
    # A shared tag also joins fragments of the same speaker for turn boundaries.
    starts=[r[0] for r in turns]
    def label(a,b):
        mid=(a+b)/2
        i=bisect_right(starts,mid)
        group=turns[max(0,i-3):i+2]
        if not group:return '미확인'
        lo,hi,who=max(group,key=lambda t:(min(t[1],b)-max(t[0],a),-abs(mid-(t[0]+t[1])/2)))
        if a-hi>1 or lo-b>1:return '미확인'
        return tags[who]
    label.changes=sorted(round((a[1]+b[0])*8000) for a,b in zip(turns,turns[1:]) if tags[a[2]]!=tags[b[2]])
    return label
