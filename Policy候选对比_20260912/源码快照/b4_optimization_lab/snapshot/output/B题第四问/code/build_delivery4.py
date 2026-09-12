"""Package reports, locked results, policy and necessary prior-question modules."""
from pathlib import Path
import sys,json,hashlib,platform,zipfile,tempfile,subprocess,os
import numpy,scipy,shapely
ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT.parents[1]


def main():
    source=[]
    source.extend(ROOT.glob('code/*.py'))
    source.extend(ROOT.parent/'B题第三问/code'/name for name in ['controller.py','geometry3.py','report_style.py'])
    source.append(ROOT.parent/'B题第一问/code/geometry.py')
    source.extend((ROOT.parent/'B题第三问/simulator/jammer_sim').glob('*.py'))
    source.extend((ROOT.parent/'B题第三问/simulator_v2/jammer_sim').glob('*.py'))
    source.extend((ROOT/'server3090/code').glob('*.py'))
    inputs=[WORK/'CUMCM2026Problems/B题/B题.pdf',WORK/'CUMCM2026Problems/B题/附件/附件1.docx',WORK/'CUMCM2026Problems/B题/附件/附件2.docx']
    provenance=dict(source='synthetic_not_official',date='2026-09-11',platform=platform.platform(),
                    python=sys.version,versions=dict(numpy=numpy.__version__,scipy=scipy.__version__,shapely=shapely.__version__),
                    final_config=json.loads((ROOT/'results/selected_config.json').read_text()),
                    sha256={str(p.relative_to(WORK)):hashlib.sha256(p.read_bytes()).hexdigest() for p in source})
    provenance['input_sha256']={str(p.relative_to(WORK)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    (ROOT/'results/provenance.json').write_text(json.dumps(provenance,ensure_ascii=False,indent=2))
    files=source+inputs+list(ROOT.glob('*.md'))+list(ROOT.glob('*.docx'))+list(ROOT.glob('*.pdf'))+list(ROOT.glob('requirements*.txt'))
    files.extend(p for p in (ROOT/'server3090').rglob('*') if p.is_file() and p.suffix in ('.json','.jsonl','.md'))
    files.extend((ROOT.parent/'B题第三问/simulator_v2').glob('*.md'))
    files.extend((ROOT/'results').rglob('*.json'));files.extend((ROOT/'results').rglob('*.jsonl'));files.extend((ROOT/'figures').glob('*.png'))
    # Preserve the coarse/refined search scripts used to produce numerical tables.
    for name in ('ring_search.py','ring_refine.py'):
        p=WORK/'tmp/b4'/name
        if p.exists():files.append(p)
    out=ROOT/'B题第四问_报告与算法运行包.zip'
    prefix='B4算法运行包'
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(set(files)):
            z.write(p,str(Path(prefix)/p.relative_to(WORK)))
        z.writestr(prefix+'/开始阅读.md','# 第四问报告与算法运行包\n\n先阅读 output/B题第四问/运行与复现说明.md，再打开同目录计算报告。\n\n保持目录结构，在本目录运行说明中的命令。报告和所有指标均标明合成验证，尚无官方正式结果。\n')
    with tempfile.TemporaryDirectory(prefix='b4_bundle_',dir=WORK/'tmp/b4') as tmp:
        with zipfile.ZipFile(out) as z:z.extractall(tmp)
        root=Path(tmp)/prefix
        config=json.loads((root/'output/B题第四问/results/selected_config.json').read_text())
        program="import sys,json;sys.path.insert(0,'output/B题第四问/code');from experiments4 import run_one;cfg=json.load(open('output/B题第四问/results/selected_config.json'));r=run_one((200,'boundary','smooth','mixed',cfg,None));assert r['complete'];print(json.dumps(r))"
        process=subprocess.run([sys.executable,'-c',program],cwd=root,text=True,capture_output=True,check=True)
        result=json.loads(process.stdout)
        expected=json.loads((ROOT/'results/runs/selected_200_boundary_smooth/summary.json').read_text())
        assert result['virtual_time_s']==expected['virtual_time_s']
        assert result['cleared_channels']==expected['cleared_channels']
        env=dict(os.environ,B4_ROOT=str(root/'output/B题第四问'),JAMMER_V2_ROOT=str(root/'output/B题第三问/simulator_v2'),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
        subprocess.run([sys.executable,str(root/'output/B题第四问/server3090/code/validate_server4.py'),'--mode','smoke','--out',str(root/'bundle_v2_smoke')],cwd=root,env=env,text=True,capture_output=True,check=True)
        check=dict(v2_extracted_smoke_cases=20,package_file=out.name,package_sha256=hashlib.sha256(out.read_bytes()).hexdigest(),
                   extracted_run_complete=True,virtual_time_matches=True,cleared_count=result['cleared_count'],
                   virtual_time_s=result['virtual_time_s'],member_count=len(files)+1)
        (ROOT/'qa/package_validation.json').write_text(json.dumps(check,indent=2))
    print(json.dumps(check,indent=2))

if __name__=='__main__':main()
