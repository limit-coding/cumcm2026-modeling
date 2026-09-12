"""Small actor/critic; NumPy inference keeps execution independent of PyTorch."""
import numpy as np

CONTEXT = 16
FEATURES = 32
WIDTH = 64
MAX_ACTIONS = 40


def initial_weights(seed=1):
    rng=np.random.default_rng(seed)
    result={}
    for head,dim in [('actor',FEATURES),('critic',CONTEXT)]:
        for index,(a,b) in enumerate([(dim,WIDTH),(WIDTH,WIDTH),(WIDTH,1)]):
            limit=np.sqrt(6/(a+b))
            result[f'{head}.{2*index}.weight']=rng.uniform(-limit,limit,(b,a)).astype(np.float32) if index<2 else np.zeros((b,a),np.float32)
            result[f'{head}.{2*index}.bias']=np.zeros(b,np.float32)
    return result


def forward(weights,head,x):
    x=np.asarray(x,dtype=np.float32)
    for i in (0,2,4):
        x=x@weights[f'{head}.{i}.weight'].T+weights[f'{head}.{i}.bias']
        if i<4:x=np.tanh(x)
    return x.squeeze(-1)


class Actor:
    def __init__(self,weights=None,*,seed=1,stochastic=False):
        self.weights=weights or initial_weights()
        self.rng=np.random.default_rng(seed)
        self.stochastic=stochastic

    def select(self,features,priors):
        features=np.asarray(features,np.float32);priors=np.asarray(priors,np.float32)
        logits=forward(self.weights,'actor',features)+priors
        probs=np.exp((logits-logits.max()).astype(np.float64));probs/=probs.sum()
        index=int(self.rng.choice(len(probs),p=probs)) if self.stochastic else int(np.argmax(logits))
        return index,float(np.log(probs[index])),float(forward(self.weights,'critic',features[0,:CONTEXT]))


def load_weights(path):
    with np.load(path,allow_pickle=False) as data:
        weights={k:data[k].copy() for k in data.files}
    expected=initial_weights()
    assert weights.keys()==expected.keys()
    for key,value in weights.items():
        assert value.shape==expected[key].shape and np.isfinite(value).all(),key
    return weights
