import bootstrap_policy
from bootstrap_policy import HERE
import json
import numpy as np
from shapely.geometry import Polygon,Point
import geometry3,compare
from policies import SequentialPolicy
from evaluate import execute

original_call=SequentialPolicy.call
original_measure=SequentialPolicy.measure

def call(self,path,p=None,ch=None):
    response=original_call(self,path,p,ch);self.debug_response=response
    return response

def measure(self,ch,q):
    prior=self.known.get(ch,geometry3.disk_outer([0,0],1800.))
    try:return original_measure(self,ch,q)
    except RuntimeError:
        response=self.debug_response
        updated=geometry3.observe(prior,np.asarray(q),response['svd_deg'])
        intersection=Polygon(updated).intersection(self.remaining)
        scenario=compare.stress_case(3,'constant_positive')[0]
        source=next(t for t in scenario.targets if t.channel==ch)
        truth=Point(source.x,source.y)
        report=dict(channel=ch,point=np.asarray(q).tolist(),response=response,remaining_wkt=self.remaining.wkt,
            updated=updated.tolist(),intersection_wkt=intersection.wkt,
            prior_miss_m=Polygon(prior).distance(truth),bearing_miss_m=Polygon(updated).distance(truth),
            negative_miss_m=self.remaining.distance(truth),source=[source.x,source.y],
            actual_detect_distance=float(np.linalg.norm(np.asarray(q)-[source.x,source.y])),
            ready_channels=list(self.ready))
        (HERE/'results/failure_diagnosis.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps({k:v for k,v in report.items() if k not in ('remaining_wkt','updated')},indent=2))
        raise

if __name__=='__main__':
    SequentialPolicy.call=call;SequentialPolicy.measure=measure
    try:execute((9003,'stress_3','constant_positive','p2_dynamic',3,'failure_debug'))
    finally:SequentialPolicy.call=original_call;SequentialPolicy.measure=original_measure
