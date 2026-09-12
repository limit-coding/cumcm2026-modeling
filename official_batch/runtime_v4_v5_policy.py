"""Construct only the published v4/v5 policy; never instantiate its evaluator."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys


def prepare(spec):
    runtime = Path(spec['runtime']).resolve()
    manifest = json.loads((runtime/'MANIFEST.json').read_text(encoding='utf-8'))
    expected = {('v4', 3): 'local_50', ('v5', 4): 'j1_w100'}
    strategy = expected.get((spec['package'], spec['question']))
    if strategy is None or spec['implementation'] != strategy:
        raise ValueError('Mismatched v4/v5 package, question or algorithm')
    if manifest['mode'] != spec['question'] or manifest['strategy'] != strategy:
        raise RuntimeError('Upstream manifest selected another algorithm')
    for name, digest in manifest['files'].items():
        if hashlib.sha256((runtime/name).read_bytes()).hexdigest() != digest:
            raise RuntimeError('Frozen package changed: '+name)
    # Each official worker is a fresh process, isolating same-named core modules.
    sys.path[:0] = [str(runtime/'core'), str(runtime)]
    module_spec = importlib.util.spec_from_file_location('frozen_runtime_policy', runtime/'policy.py')
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    if module.MODE != spec['question'] or module.STRATEGY != strategy:
        raise RuntimeError('Policy entry does not match its manifest')
    config = json.loads((runtime/'config.json').read_text(encoding='utf-8'))

    def create_controller(send, log):
        controller = module.Policy(send, module.Config(**config), log, research_variant=strategy)
        actual = getattr(controller, 'history_variant' if spec['question'] == 3 else 'cross_variant', None)
        if actual != strategy:
            raise RuntimeError('Controller fell back to another algorithm')
        return controller

    return create_controller
