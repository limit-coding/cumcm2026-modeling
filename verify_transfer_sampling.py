"""Representation sensitivity diagnostic; does not change any frozen policy."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/01_41机制迁移实验'
sys.path.insert(0,str(HERE))
import bootstrap_transfer
import numpy as np
from shapely.geometry import Polygon
from reference_b import samples,overhead,predict,fisher_radius
from geometry3 import next_measure,circle

def main():
    original=np.array([[0.,0.],[200.,0.],[200.,30.],[0.,30.]])
    subdivided=np.vstack((np.column_stack((np.linspace(0,200,11),np.zeros(11))),[[200.,30.],[0.,30.]]))
    x=np.array([-100.,100.]);rows=[]
    assert Polygon(original).equals(Polygon(subdivided))
    for name,poly in [('four_corners',original),('same_shape_subdivided_bottom',subdivided)]:
        rows.append(dict(representation=name,area=Polygon(poly).area,vertex_mean=poly.mean(axis=0).tolist(),
            area_centroid=list(Polygon(poly).centroid.coords)[0],mec_radius=circle(poly)[1],
            samples=samples(poly).tolist(),overhead_s=overhead(poly),predicted_future_s=predict(poly,x)['future'],
            fisher_radius_m=fisher_radius(poly,x),policy01_next=next_measure(poly,x,'lookahead',30.).tolist()))
    result=dict(equal_geometric_sets=True,valid=True,cases=rows,
                interpretation='Heuristic sampling depends on polygon representation; this is not a source-containment or clear-certificate failure. New weighting requires a separately frozen experiment.')
    (HERE/'results/sampling_diagnostic.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
