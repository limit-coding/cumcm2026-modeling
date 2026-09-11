"""Verify frozen evidence and package current and historical count rankings."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--original',type=Path,required=True)
    parser.add_argument('--current',type=Path,required=True)
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    validation={'datasets':{},'runs':0,'passed_runs':0,'audited_runs':0,'actions_replayed':0,
                'source_files_verified':0,'case_files_verified':0,'case_count_per_policy_per_count':200,
                'counts':list(range(10,17))}
    for label, root, expected in (('original',args.original,8600),('current',args.current,800)):
        groups=[]
        for n in range(10,17):
            suite=root/f'n{n}'
            manifest=read(suite/'manifest.json')
            audit=read(suite/'audit.json')
            rows=read(suite/'rows.json')
            cases=read(suite/'case_manifest.json')
            assert len(rows)==expected==audit['runs']==audit['passed']
            assert all(r['passed'] and r['total_targets']==n and r['cleared_count']==n for r in rows)
            assert len(cases)==200 and not audit['failures']
            for name, digest in manifest['spec']['source_sha256'].items():
                assert hashlib.sha256((suite/'source'/name).read_bytes()).hexdigest()==digest,(label,n,name)
                validation['source_files_verified']+=1
            for name, digest in cases.items():
                assert hashlib.sha256((suite/'cases'/(name+'.json')).read_bytes()).hexdigest()==digest
                validation['case_files_verified']+=1
            item=dict(count=n,runs=expected,passed=expected,audited=expected,
                      actions_replayed=audit['actions_replayed'],
                      targets_cleared=sum(r['cleared_count'] for r in rows),
                      wall_seconds=read(suite/'progress.json')['elapsed_this_launch_s'])
            groups.append(item)
            for key in ('runs','actions_replayed'):
                validation[key]+=item[key]
            validation['passed_runs']+=expected
            validation['audited_runs']+=expected
        validation['datasets'][label]=groups
    comparison=read(args.report/'version_comparison.json')
    assert len(comparison)==7
    assert sum(v['baseline_repeated_cases'] for v in comparison.values())==1400
    assert all(v['baseline_identical_traces']==200 for v in comparison.values())
    for n in range(10,17):
        r=read(args.report/f'n{n}.json')
        assert r['case_count']==200 and len(r['policies'])==43
        assert all(p['runs']==p['passed']==200 and p['eligible'] for p in r['policies'])
    validation['baseline_identical_repeat_traces']=1400
    validation['ranked_current_policy_results']=60200
    validation['unique_count_seed_layout_error_scenarios']=1400
    validation['all_complete_and_verified']=True
    (args.report/'validation.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    target=args.report/'Benchmark_10到16个_每组200局.zip'
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for path in sorted(args.report.rglob('*')):
            if path.is_file() and path.suffix!='.zip' and '__pycache__' not in path.parts and path.name!='package_sha256.txt':
                archive.write(path,'report/'+str(path.relative_to(args.report)))
        for label,root in (('original',args.original),('current',args.current)):
            for n in range(10,17):
                suite=root/f'n{n}'
                for path in sorted(suite.rglob('*')):
                    if path.is_file() and 'runs' not in path.relative_to(suite).parts and path.suffix!='.lock':
                        archive.write(path,'data/'+label+'/'+str(path.relative_to(root)))
            for path in sorted(root.iterdir()):
                if path.is_file() and path.suffix in ('.json','.sh'):
                    archive.write(path,'data/'+label+'/'+path.name)
        frozen=args.current/'n10/source'
        for path in sorted(frozen.rglob('*')):
            if path.is_file():
                archive.write(path,'reproduce/'+str(path.relative_to(frozen)))
        for path in sorted(Path(__file__).parent.iterdir()):
            if path.is_file() and path.suffix in ('.py','.json','.md','.sh'):
                archive.write(path,'reproduce/b3_count_benchmark/'+path.name)
        archive.writestr('README.txt',
            '10～16个烟雾弹，每数量200场，当前43种策略分组测评。\n'
            'report/README.md：当前locked_b_v2榜单。\n'
            'report/N10.md～N16.md：各数量完整43策略榜。\n'
            'report/旧版对照/：同一1400场景的旧版43策略榜。\n'
            'report/previous/：旧1000场事后按数量分组，样本量不均衡。\n'
            'report/189秒复现实例/：01号189.09秒案例，附离线HTML回放、源码、场景与两局完整动作日志。\n'
            'data/original/：原43策略60200局，逐数量保存rows/cases/source/audit。\n'
            'data/current/：新版41–43与01的5600局补测；重复01的1400条动作轨迹与原版完全一致。\n'
            'report/validation.json：65800局核验汇总，源码与场景校验。\n'
            'reproduce/：当前冻结运行源码与榜单生成工具。\n'
            '重新生成主榜：进入reproduce后执行 python3 -B b3_count_benchmark/analyze.py --source ../data/original --current-source ../data/current --out ../regenerated_report\n'
            '依赖环境版本见data中的manifest.json。\n'
            '全部批量逐动作压缩日志留在服务器，未放入此包；来源路径见报告。\n')
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
    digest=hashlib.sha256(target.read_bytes()).hexdigest()
    (args.report/'package_sha256.txt').write_text(digest+'  '+target.name+'\n',encoding='utf-8')
    print(json.dumps(dict(package=str(target),bytes=target.stat().st_size,sha256=digest,validation=validation),ensure_ascii=False))


if __name__=='__main__':
    main()
