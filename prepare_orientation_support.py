"""Prepare reviewed analysis/CLI helpers; never modify frozen policy sources."""
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def main():
    diagnostics=(ROOT/'diagnose_history_prediction.py').read_text(encoding='utf-8')
    diagnostics=diagnostics.replace('analyze_history_prediction','analyze_orientation').replace("('error','layout')", "('error','layout','profile')")
    diagnostics=diagnostics.replace("ROOT/'.agents/skills/statistical-analysis/scripts/assumption_checks.py'", "HERE/'support/assumption_checks.py'")
    (ROOT/'diagnose_orientation.py').write_text(diagnostics,encoding='utf-8')
    cli=(ROOT/'run_history_model.py').read_text(encoding='utf-8')
    cli=cli.replace('public-residual','continuous-orientation').replace('测向残差预测实验','朝向分区外包实验')
    cli=cli.replace("History experiment recommendation:","Orientation experiment recommendation:")
    cli=cli.replace("ap.add_argument('--check'", "ap.add_argument('--profile',type=int,choices=range(8),default=0)\n    ap.add_argument('--check'")
    cli=cli.replace("ex.execute((3,stage,a.count,a.seed,a.layout,a.error,0,v,True))", "ex.execute((4,stage,a.count,a.seed,a.layout,a.error,a.profile,v,True))").replace("f'q3_{stage}'", "f'q4_{stage}'")
    (ROOT/'run_orientation_model.py').write_text(cli,encoding='utf-8')
    support=ROOT/'output/朝向分区外包实验/support';support.mkdir(exist_ok=True)
    helper=Path.home()/'.codex/skills/statistical-analysis/scripts/assumption_checks.py'
    (support/'assumption_checks.py').write_bytes(helper.read_bytes())

if __name__=='__main__':main()
