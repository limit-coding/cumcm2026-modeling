"""Safety and causal-isolation checks, not implementation mirror tests."""
import itertools
import json
import math
import unittest
import numpy as np
from shapely.ops import unary_union
from . import B3, HERE
from .planners import EmptySweepPlanner, open_tsp, TargetLocalizer, LocalizerConfig
from .policies import PDFPolicy, ExperimentConfig, FrozenLocalizerAblation
from geometry3 import DOMAIN, cover_disk, disk_outer, observe, circle
from controller import Config, Controller
from jammer_sim.engine import Session
from jammer_sim.client import Robot, LocalTransport
from jammer_sim.scenario import Scenario, Target, generate


class GeometryTests(unittest.TestCase):
    def test_ring_covers_continuous_domain(self):
        planner=EmptySweepPlanner()
        for radial in (0,5,500,999,1200,1800,2500,5000):
            for phase in (0,.123,math.pi):
                _,points=planner.plan(radial*np.array([math.cos(phase),math.sin(phase)]))
                self.assertTrue(DOMAIN.difference(unary_union([cover_disk(q) for q in points])).is_empty)

    def test_exact_tsp_against_exhaustive_routes(self):
        rng=np.random.default_rng(401)
        for n in range(1,8):
            p=rng.normal(size=(n,2)); start=np.array([1.2,-.7])
            route,length=open_tsp(start,p)
            def cost(order):
                return sum(np.linalg.norm(p[j]-(start if k==0 else p[order[k-1]])) for k,j in enumerate(order))
            optimum=min(map(cost,itertools.permutations(range(n))))
            self.assertAlmostEqual(length,optimum,places=10)
            self.assertAlmostEqual(cost(route),length,places=10)
        self.assertEqual(open_tsp(np.zeros(2),[]),([],0.))

    def test_polygon_contains_truth_after_wrapped_observations(self):
        target=np.array([500.,-.1]); poly=disk_outer([0,0],1800.)
        from shapely.geometry import Polygon, Point
        for q,error in [(np.zeros(2),1.),(np.array([300.,100.]),-1.),(np.array([510.,30.]),1.)]:
            d=target-q
            angle=round((math.degrees(math.atan2(d[1],d[0]))+error)%360,2)%360
            poly=observe(poly,q,angle)
            self.assertTrue(Polygon(poly).buffer(1e-6).covers(Point(*target)))

    def test_all_localizers_guarantee_reception_and_are_deterministic(self):
        poly=observe(disk_outer([0,0],1800.),np.zeros(2),359.99)
        for mode in ('gain','rollout','frozen'):
            loc=TargetLocalizer(LocalizerConfig(mode))
            q=loc.select(poly,np.zeros(2))
            self.assertLessEqual(float(np.max(np.linalg.norm(poly-q,axis=1))),999.5)
            np.testing.assert_array_equal(q,loc.select(poly,np.zeros(2)))


class StateMachineTests(unittest.TestCase):
    def execute(self,scenario,timing):
        session=Session(scenario); trace=[]
        robot=Robot(LocalTransport(session.dispatch),prefix='test')
        def io(path,fields):
            result=robot.action(path,**fields); trace.append((path,fields,result)); return result
        policy=PDFPolicy(io,Config(),lambda row:None,ExperimentConfig(timing,'gain'))
        result=policy.run()
        self.assertTrue(result['complete'],result)
        self.assertEqual(session.evaluation()['cleared_fraction'],1)
        return trace,result

    def test_near_does_not_force_deferred_clear_and_empty_channels_proven(self):
        planner=EmptySweepPlanner(); _,route=planner.plan(np.zeros(2))
        p=route[0]
        s=Scenario(3,(Target(1,*p,1000.),Target(20,0.,0.,1000.)),fixture=True)
        immediate,_=self.execute(s,'immediate')
        deferred,result=self.execute(s,'deferred')
        self.assertEqual(immediate[1][2]['measure_result'],'near')
        self.assertEqual(immediate[2][0],'/clear')
        self.assertEqual(deferred[1][2]['measure_result'],'near')
        self.assertEqual(deferred[2][0],'/measure')
        paths=[x[0] for x in deferred]
        self.assertTrue(all(x!='/measure' for x in paths[paths.index('/clear'):]))
        self.assertEqual(list(result['states'].values()).count('EMPTY'),18)

    def test_original_control_methods_are_inherited_unchanged(self):
        for name in ('run','scan','measure','clear','share','call'):
            self.assertIs(getattr(FrozenLocalizerAblation,name),getattr(Controller,name))

    def test_localizer_adapter_reproduces_baseline_when_using_frozen_selector(self):
        config=Config(**json.loads((B3/'results/selected_config.json').read_text()))
        for layout,error in [('uniform','smooth'),('boundary','constant_negative'),('minimum_radius','hashed')]:
            scenario=generate(seed=8917,layout=layout,error_model=error)
            traces=[]
            for adapted in (False,True):
                session=Session(scenario);trace=[]
                robot=Robot(LocalTransport(session.dispatch),prefix='equivalence')
                def io(path,fields):
                    response=robot.action(path,**fields)
                    trace.append((path,fields,{k:v for k,v in response.items()
                                  if k not in ('real_timestamp_ms','remaining_real_duration_s')}))
                    return response
                policy=(FrozenLocalizerAblation(io,config,lambda row:None,'frozen') if adapted
                        else Controller(io,config,lambda row:None))
                self.assertTrue(policy.run()['complete'])
                traces.append(trace)
            self.assertEqual(traces[0],traces[1])

    def test_sixteen_ready_are_not_sixteen_cleared(self):
        _,route=EmptySweepPlanner().plan(np.zeros(2));p=route[0]
        s=Scenario(13,tuple(Target(ch,*p,1000.) for ch in range(1,17)))
        immediate,_=self.execute(s,'immediate')
        deferred,result=self.execute(s,'deferred')
        im_measure=[a[1]['channel'] for a in immediate if a[0]=='/measure']
        de_measure=[a[1]['channel'] for a in deferred if a[0]=='/measure']
        self.assertEqual(max(im_measure),16)
        self.assertEqual(max(de_measure),20)
        self.assertEqual(result['cleared_count'],16)

    def test_failed_clear_never_claims_success(self):
        def io(path,fields):
            if path=='/enter': return dict(accepted=True,virtual_time_s=0.,remaining_real_duration_s=1200)
            if path=='/measure': return dict(accepted=True,virtual_time_s=5.,measure_result='near')
            if path=='/clear': return dict(accepted=True,virtual_time_s=8.,clear_result='no_target_in_range')
            return dict(accepted=True,virtual_time_s=8.)
        result=PDFPolicy(io,Config(),lambda row:None,ExperimentConfig()).run()
        self.assertFalse(result['complete'])
        self.assertIn('Guaranteed clear failed',result['stop_reason'])


if __name__=='__main__': unittest.main(verbosity=2)
