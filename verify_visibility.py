"""Independent continuous-point/half-plane checks and baseline replay identity."""
from pathlib import Path
import sys,json,argparse,importlib.util
import numpy as np
from shapely.geometry import MultiPoint,Point
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/定向可见域实验';OUT=HERE/'results'
sys.path.insert(0,str(HERE))
from visibility_geometry import visible_kernel

def geometry():
    rng=np.random.default_rng(14000912);records=[];checks=0;normal_tests=0;max_outside=0.;max_range=0.;min_dot=float('inf')
    angles=np.arange(360)*2*np.pi/360;normals=np.column_stack((np.cos(angles),np.sin(angles)))
    for i in range(400):
        pshape=MultiPoint(rng.normal(size=(9,2))*rng.uniform(5,200,size=2)+[350.,0.]).convex_hull
        p=np.asarray(pshape.exterior.coords)[:-1]
        a=rng.normal(size=(2+i%4,2))*[150.,80.]+[-500.,0.]
        k=visible_kernel(p,a)
        subdiv=np.array([x for v,w in zip(p,np.roll(p,-1,axis=0)) for x in (v,(v+w)/2)])
        other=visible_kernel(subdiv,a[::-1])
        assert k.symmetric_difference(other).area<=1e-6*max(1.,k.area)
        if k.is_empty:records.append(dict(index=i,nonempty=False));continue
        qs=np.vstack((np.asarray(k.exterior.coords)[:-1],np.asarray(k.centroid.coords)))
        weights=rng.dirichlet(np.ones(len(p)),size=20)
        sources=np.vstack((p,weights@p))
        for source in sources:
            hull=MultiPoint(np.vstack((a,source))).convex_hull
            radius=max(np.linalg.norm(a-source,axis=1))
            legal=normals[np.min(normals@(a-source).T,axis=1)>=-1e-10]
            for q in qs:
                outside=hull.distance(Point(*q));excess=float(np.linalg.norm(q-source)-radius)
                assert outside<1e-7 and excess<1e-7
                max_outside=max(max_outside,outside);max_range=max(max_range,excess);checks+=1
                if len(legal):
                    dot=legal@(q-source);assert min(dot)>=-1e-7
                    min_dot=min(min_dot,float(min(dot)));normal_tests+=len(dot)
        records.append(dict(index=i,nonempty=True,vertices=len(p),anchors=len(a),area_m2=k.area))
    OUT.mkdir(exist_ok=True)
    result=dict(valid=True,random_polygons=400,nonempty=sum(r['nonempty'] for r in records),continuous_position_checks=checks,
        normal_checks=normal_tests,max_convex_hull_outside_m=max_outside,max_radius_excess_m=max_range,minimum_legal_halfplane_dot=min_dot,
        representation_invariance=True,scope='Numerical property tests supplement PROOF.md; finite tests do not replace proof',records=records)
    (OUT/'geometry_verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='records'},indent=2))

def identity():
    spec=importlib.util.spec_from_file_location('visibility_experiment',HERE/'experiment.py')
    ex=importlib.util.module_from_spec(spec);spec.loader.exec_module(ex)
    from q4_redesign import Redesign4
    rows=[json.loads(s) for s in (OUT/'smoke.jsonl').read_text(encoding='utf-8').splitlines()];checks=[]
    ex.old.Research4=Redesign4
    for r in rows:
        if r['variant']!='base':continue
        b=ex.old.execute((4,'identity',r['n'],r['seed'],r['layout'],r['error'],r['profile'],'exact',False))
        assert b['valid'] and r['valid'] and b['action_trace_sha256']==r['action_trace_sha256'] and b['virtual_time_s']==r['virtual_time_s']
        checks.append(dict(n=r['n'],seed=r['seed'],valid=True))
    assert len(checks)==7
    (OUT/'identity.json').write_text(json.dumps(dict(valid=True,additional_runs=7,cases=checks),indent=2),encoding='utf-8')
    print('Baseline identity with current exact:',len(checks),'/7')

def delivery():
    import hashlib,zipfile
    manifest=json.loads((HERE/'delivery_manifest.json').read_text(encoding='utf-8'))
    for name,want in manifest.items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==want,name
    frozen=json.loads((OUT/'frozen.json').read_text(encoding='utf-8'))
    with zipfile.ZipFile(HERE/'source_snapshot.zip') as z:
        assert set(z.namelist())==set(frozen)
        for name,want in frozen.items():assert hashlib.sha256(z.read(name)).hexdigest()==want,name
    test=[json.loads(s) for s in (OUT/'test.jsonl').read_text(encoding='utf-8').splitlines()]
    manual=list(OUT.glob('q4_manual_*/*/summary.json'));assert len(manual)==2
    for path in manual:
        r=json.loads(path.read_text(encoding='utf-8'))
        ref=next(x for x in test if x['seed']==r['seed'] and x['variant']==r['variant'])
        assert r['valid'] and r['action_trace_sha256']==ref['action_trace_sha256'] and r['virtual_time_s']==ref['virtual_time_s']
    print('Delivery hashes:',len(manifest),'Frozen archive:',len(frozen),'CLI exact replays:',len(manual))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['geometry','identity','delivery']);a=ap.parse_args()
    {'geometry':geometry,'identity':identity,'delivery':delivery}[a.action]()
