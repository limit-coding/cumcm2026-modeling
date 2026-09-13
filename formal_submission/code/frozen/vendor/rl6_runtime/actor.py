"""Portable phase-specific action value forests, driven solely by public features."""
import numpy as np

def inputs(features):
    x=np.asarray(features,np.float32);base=np.repeat(x[:1],len(x),axis=0)
    return np.concatenate([x,base,x-base],axis=1)

def compile_model(model):
    arrays=[[] for _ in range(5)];roots=[];offset=0
    for tree in model['trees']:
        roots.append(offset)
        for values,key in zip(arrays,('left','right','feature','threshold','value')):
            a=np.asarray(tree[key]);values.append(np.where(a<0,a,a+offset) if key in ('left','right') else a)
        offset+=len(tree['left'])
    return (*[np.concatenate(a) for a in arrays],np.asarray(roots))

def tree_values(model,x):
    x=np.asarray(x,np.float32);left,right,feature,threshold,value,roots=model
    ids=np.repeat(roots[None,:],len(x),axis=0);rows=np.arange(len(x))[:,None]
    for _ in range(48):
        active=left[ids]>=0
        if not active.any():break
        ids=np.where(active,np.where(x[rows,np.maximum(0,feature[ids])]<=threshold[ids],left[ids],right[ids]),ids)
    assert np.all(left[ids]<0)
    return 100*value[ids]

class Actor:
    def __init__(self,model=None,*,margin=3.,risk=0.,phases=None,force_at=None,force_action=None,explore_seed=None):
        self.models={k:compile_model(v) for k,v in model['phases'].items()} if model else {}
        self.margin=margin;self.risk=risk;self.phases=set(phases) if phases else set(self.models)
        self.force_at=force_at;self.force_action=force_action;self.index=0;self.forced_seen=False
        self.rng=np.random.default_rng(explore_seed) if explore_seed is not None else None
        self.changed={}
    def select(self,phase,features):
        selected=0
        if phase in self.phases and phase in self.models:
            values=tree_values(self.models[phase],inputs(features));delta=values-values[:1]
            scores=delta.mean(axis=1)-self.risk*delta.std(axis=1);best=int(np.argmax(scores))
            if scores[best]>self.margin:selected=best
        if self.rng is not None and self.changed.get(phase,0)<2 and self.rng.random()<.12:selected=int(self.rng.integers(len(features)))
        if self.index==self.force_at:
            assert 0<=self.force_action<len(features);selected=self.force_action;self.forced_seen=True
        self.index+=1;self.changed[phase]=self.changed.get(phase,0)+int(selected!=0)
        return selected
