"""Check circular residual arithmetic, exact fallback and predictive geometry."""
from pathlib import Path
import json,math,sys
import numpy as np
from scipy.spatial import ConvexHull
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/测向残差预测实验'
sys.path.insert(0,str(HERE))
from history_policy import error_nodes,conditional_predict
from reference_b import predict,samples
from geometry3 import bearing_clip

def main():
    g=np.array([1000.,0.]);q=np.zeros(2)
    assert error_nodes([],g,q,'constant')==(-1.,0.,1.)
    assert error_nodes([(q,359.)],g,q,'constant')==(-1.,-1.,-.5)
    assert error_nodes([(q,1.)],g,q,'constant')==(.5,1.,1.)
    assert error_nodes([(g,180.)],g,q,'constant')==(-1.,0.,1.)
    p2=np.array([500.,0.]);history=[(q,1.),(p2,-1.)]
    assert error_nodes(history,g,q,'constant')==(-.5,0.,.5)
    assert error_nodes(history,g,q,'local')[1]>.9
    assert error_nodes(history,g,p2,'local')[1]<-.9
    rng=np.random.default_rng(190999001);geometry=0
    for i in range(200):
        points=rng.normal(size=(10,2))*rng.uniform(10,200)
        poly=points[ConvexHull(points).vertices];point=rng.normal(size=2)*200
        original=poly.copy()
        assert conditional_predict(poly,point,[],'constant')==predict(poly,point)
        hist=[(np.array([-700.,0.]),float(rng.uniform(0,360)))]
        result=conditional_predict(poly,point,hist,'constant')
        assert all(np.isfinite(v) and v>=0 for v in result.values())
        for latent in samples(poly):
            delta=latent-point
            if np.linalg.norm(delta)<=5:continue
            for error in error_nodes(hist,latent,point,'local'):
                assert -1<=error<=1
                angle=round((math.degrees(math.atan2(delta[1],delta[0]))+error)%360,2)%360
                child=bearing_clip(poly,point,angle)
                from shapely.geometry import Polygon,Point
                assert len(child)>=3 and Polygon(child).distance(Point(*latent))<1e-6
                geometry+=1
        assert np.array_equal(poly,original)
    record=dict(valid=True,arithmetic_checks=7,exact_fallback_cases=200,predictive_geometry_checks=geometry,input_preserved=True)
    (HERE/'results').mkdir(exist_ok=True)
    (HERE/'results/kernel.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    print(json.dumps(record))

if __name__=='__main__':main()
