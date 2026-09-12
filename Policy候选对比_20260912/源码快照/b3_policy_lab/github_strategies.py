"""Adapters for the strategies imported in c12b1b10, using the shared v2 transport."""
from contextlib import contextmanager
import sys
from . import ROOT

FOLDERS = ('持续优化', '扫描点密度实验', '双Policy动态点数实验', '交替点组实验', '融合优化实验')


def source_files():
    return sorted(p for folder in FOLDERS for p in (ROOT/'output'/folder).glob('*.py'))


@contextmanager
def imports():
    # Load the catalog's engine first; upstream bootstraps also mention the old engine.
    import jammer_sim.engine
    old = sys.path[:]
    try:
        for folder in ('B题第一问/code', 'B题第四问/code'):
            sys.path.insert(0, str(ROOT/'output'/folder))
        for folder in FOLDERS:
            sys.path.insert(0, str(ROOT/'output'/folder))
        yield
    finally:
        sys.path[:] = old


def add_recipes(add, config):
    def register(family, variant_id, title, **options):
        add('github_'+variant_id, title, 'GitHub c12b1b10 已有实现；统一接入 v2，同场景重新测评。',
            'github', config, family=family, variant=variant_id, options=options,
            upstream_commit='c12b1b10')
    for v, exact, center in [('exact',True,False),('center',False,True),('center_exact',True,True)]:
        register('improved', v, '定位增量 / '+v, exact_clear=exact, center=center)
    for v, n, free in [('common8',8,False),('common9',9,False),('free8',8,True),('free9',9,True)]:
        register('density', v, '扫描点密度 / '+v, total=n, free=free)
    for v in ('p1_fixed','p2_fixed','p1_dynamic','p2_dynamic'):
        register('sequential', v, '逐频道双 Policy / '+v,
                 deferred=v.startswith('p2'), dynamic=v.endswith('dynamic'))
    for v, m, mode in [('tri_pool',3,'pool'),('tri_stage',3,'stage'),('tri_adaptive',3,'adaptive'),
                       ('square_pool',4,'pool'),('square_stage',4,'stage'),
                       ('square_adaptive',4,'adaptive'),('square_rr',4,'rr')]:
        register('group', v, '交替点组 / '+v, m=m, mode=mode)
    for v in ('hybrid','region','route','step','region_route','region_step','route_step','all'):
        register('fusion', v, '融合优化消融 / '+v, variant=v)
    for v in ('bound_original','bound_all','guarded_all'):
        register('bound', v, ('最终融合推荐 / ' if v=='guarded_all' else '数量上界 / ')+v)


def build(entry, robot, log):
    from controller import Config
    io = lambda path, fields: robot.action(path, **fields)
    args = (io, Config(**entry['config']), log)
    options = entry['options']
    with imports():
        family = entry['family']
        if family == 'improved':
            from improvements import Improved3
            return Improved3(*args, **options)
        if family == 'density':
            import controller
            from density import functions, Instrumented
            # Upstream changes module globals. Scope them to a single serial run,
            # including construction, and restore even when execution raises.
            class DensityAdapter:
                def run(self):
                    original = controller.stations, controller.sectors, controller.flexible_route
                    try:
                        controller.stations, controller.sectors, controller.flexible_route = functions(**options)
                        return Instrumented(*args).run()
                    finally:
                        controller.stations, controller.sectors, controller.flexible_route = original
            return DensityAdapter()
        if family == 'sequential':
            from policies import SequentialPolicy
            return SequentialPolicy(*args, **options)
        if family == 'group':
            from group_policy import GroupPolicy
            return GroupPolicy(*args, **options)
        if family == 'fusion':
            from fusion_policy import FusionPolicy
            return FusionPolicy(*args, **options)
        if family == 'bound':
            from count_bound_policy import BoundOriginal, BoundFusion
            from guarded_policy import GuardedFusion
            if entry['variant'] == 'bound_original':
                return BoundOriginal(*args)
            cls = {'bound_all': BoundFusion, 'guarded_all': GuardedFusion}[entry['variant']]
            return cls(*args, variant='all')
    raise ValueError('Unknown GitHub strategy family: '+family)
