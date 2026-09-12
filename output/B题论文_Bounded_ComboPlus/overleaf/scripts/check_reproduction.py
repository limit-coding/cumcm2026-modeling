"""Run one deterministic example for each question in fresh Python processes."""
from pathlib import Path
import subprocess,sys,json,tempfile
ROOT=Path(__file__).resolve().parents[1];SOURCE=ROOT/'source'
programs={
 1: r'''from geometry import solve
r=solve([[-1000,0],[540,-866.0254037844],[520,900.6664199358]],[1,121,241])
assert abs(r['diameter_m']-40)<1e-7 and not r['diameter_disk_covers']
assert abs(r['mec_radius_m']-40/(3**.5))<1e-7
print(json.dumps({'diameter_m':r['diameter_m'],'mec_radius_m':r['mec_radius_m']}))''',
 2: r'''from active_solver import ActiveObjective
r=ActiveObjective(128,.00002).evaluate([969,498],True)
assert abs(r['worst']-98.0983648489469)<1e-7
print(json.dumps({'point':r['q'],'worst_upper_m':r['worst']}))''',
 3: r'''sys.path.insert(0,str(Path.cwd()/'output/01_41机制迁移实验'))
import experiment
r=experiment.execute((3,'paper_check',10,110200000,'uniform','zero',0,'bounded',False))
assert r['valid'] and abs(r['virtual_time_s']-3152.786286)<1e-7
print(json.dumps({'seed':110200000,'cleared':r['cleared_count'],'total_s':r['virtual_time_s'],'trace_sha256':r['action_trace_sha256']}))''',
 4: r'''from q4_combo_refinement import experiment
import tempfile
with tempfile.TemporaryDirectory(prefix='q4-paper-check-') as d:
 experiment.OUT=Path(d)
 r=experiment.execute(('paper_check',10,942000,'uniform','hashed','mixed','fraction35'))
 assert r['passed'] and abs(r['total_s']-5694.774667)<1e-7
 print(json.dumps({'seed':942000,'cleared':r['result']['cleared_count'],'total_s':r['total_s'],'action_sha256':r['action_sha256']}))'''
}
folders={1:SOURCE/'output/B题第一问/code',2:SOURCE/'output/B题第二问/code',3:SOURCE,4:SOURCE}
out={}
for q,script in programs.items():
 completed=subprocess.run([sys.executable,'-c','import json,sys;from pathlib import Path\n'+script],cwd=folders[q],capture_output=True,text=True,check=True)
 out[str(q)]=json.loads(completed.stdout.strip().splitlines()[-1])
(ROOT/'data/reproduction_smoke.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out,indent=2))
