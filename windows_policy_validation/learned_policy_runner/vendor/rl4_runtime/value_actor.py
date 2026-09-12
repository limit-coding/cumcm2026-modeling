"""Public-feature, portable conservative action-value inference."""
import numpy as np

def inputs(features):
    x=np.asarray(features,np.float32);base=np.repeat(x[:1],len(x),axis=0)
    return np.concatenate([x,base,x-base],axis=1)

def compile_model(model):
    groups=[[] for _ in range(5)];roots=[];offset=0
    for tree in model['trees']:
        roots.append(offset)
        for group,key in zip(groups,('left','right','feature','threshold','value')):
            a=np.asarray(tree[key])
            if key in ('left','right'):a=np.where(a<0,a,a+offset)
            group.append(a)
        offset+=len(tree['left'])
    return (*[np.concatenate(g) for g in groups],np.asarray(roots))

def tree_values(model,x):
    x=np.asarray(x,np.float32);left,right,feature,threshold,value,roots=model
    ids=np.repeat(roots[None,:],len(x),axis=0);rows=np.arange(len(x))[:,None]
    for _ in range(32):
        active=left[ids]>=0
        if not active.any():break
        new=np.where(x[rows,np.maximum(0,feature[ids])]<=threshold[ids],left[ids],right[ids]);ids=np.where(active,new,ids)
    assert np.all(left[ids]<0)
    return 100*value[ids]

class ValueActor:
    def __init__(self,model=None,margin=3.,force_at=None,force_action=None,*,mode='both',risk=0.):
        self.model=compile_model(model) if model is not None else None;self.margin=margin;self.mode=mode;self.risk=risk
        self.force_at=force_at;self.force_action=force_action;self.index=0;self.changed={'route':0,'local':0};self.forced_seen=False
        assert mode in ('both','route','local') and risk>=0

    def select(self,features,priors):
        x=np.asarray(features,np.float32);phase='route' if x[0,0]>.5 else 'local';allowed=min(5,len(x)) if phase=='route' else len(x);selected=0
        if self.model is not None and self.mode in ('both',phase) and self.changed[phase]<(6 if phase=='route' else 16):
            values=tree_values(self.model,inputs(x[:allowed]));delta=values-values[:1]
            scores=delta.mean(axis=1)-self.risk*delta.std(axis=1);best=int(np.argmax(scores))
            if scores[best]>self.margin:selected=best
        if self.index==self.force_at:
            assert 0<=self.force_action<allowed;selected=self.force_action;self.forced_seen=True
        self.index+=1;self.changed[phase]+=int(selected!=0)
        return selected,0.,0.
