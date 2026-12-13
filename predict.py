import numpy as np

def features(audio):
    # Pool encoder states over time, retaining variation as well as the mean.
    return np.concatenate([audio.mean(axis=0),audio.std(axis=0)]).astype(np.float32)

class Rate:
    def __init__(self):
        self.history=[]
    def update(self,items,steps):
        for (d,w,v),y in zip(items,steps):
            if d>=2 and y>4 and y<max(96,17*d+48):
                self.history.append((d,w,v,(y-3)/d))
        self.history=self.history[-384:]
    def predict(self,items,mode='combined'):
        prior=3.5
        n=len(self.history)
        d=np.array([i[0] for i in items])
        if n<4:return 3+prior*d
        dur,speaker,V,r=zip(*self.history)
        r=np.clip(r,0.5,10)
        weights=np.minimum(np.array(dur)/12,1)
        mean=(np.dot(r,weights)+prior*3)/(weights.sum()+3)
        spk=np.equal.outer([str(t[1]) for t in items],list(map(str,speaker))).astype(float)
        base=(spk@(weights*r)+mean*2)/(spk@weights+2)
        if mode=='speaker':return 3+d*base
        if mode=='length':return 3+d*mean
        X=np.stack(V)
        Q=np.stack([i[2] for i in items])
        center=X.mean(axis=0)
        X,Q=X-center,Q-center
        def norm(a):return a/np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1e-6)
        X,Q=norm(X),norm(Q)
        k=X@X.T
        cross=Q@X.T
        reg=.5
        if mode=='combined':
            k+=0.18*np.equal.outer(list(map(str,speaker)),list(map(str,speaker)))
            cross+=0.18*spk
        y=mean+cross@np.linalg.solve(k+np.diag(reg/weights),r-mean)
        return 3+d*np.clip(y,0.6,10)
