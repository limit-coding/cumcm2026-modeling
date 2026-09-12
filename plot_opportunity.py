"""Explain a logged valuation change without presenting predictions as savings."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/观测机会成本实验'

def main():
    path=HERE/'results/q3_smoke/150000000_legacy_one/decisions.jsonl'
    rows=[json.loads(s) for s in path.read_text(encoding='utf-8').splitlines()]
    event=next(e for e in rows if e.get('event')=='information_waypoint')
    prediction=event['predictions'][0];fee=prediction['fee_s']
    old=prediction['legacy_benefit_s'];new=prediction['travel_benefit_s']
    fig,ax=plt.subplots(figsize=(9,4.8),layout='constrained')
    values=[old,new,fee,old-fee,new-fee]
    bars=ax.barh(['Legacy predicted benefit','Travel-aware predicted benefit','Measurement + switch fee',
                 'Legacy net prediction','Travel-aware net prediction'],values,color=['#5989ad','#289d8c','#cb794b','#5989ad','#289d8c'])
    ax.bar_label(bars,fmt='%.2f s',padding=5);ax.invert_yaxis();ax.set_xlim(0,max(values)*1.18)
    ax.set(xlabel='Predicted seconds (not measured task savings)',title=f'One logged decision: seed 150000000, channel {prediction["channel"]}')
    ax.text(.01,-.19,f'Extra travel of this information waypoint: {event["detour_m"]:.2f} m.\nOnly sensing/switch fees shown above; waypoint ranking also charges detour / 5.',transform=ax.transAxes,fontsize=9)
    (HERE/'figures').mkdir(exist_ok=True);fig.savefig(HERE/'figures/valuation_example.png',dpi=160);plt.close(fig)
    (HERE/'results/valuation_example.json').write_text(json.dumps(dict(source=path.relative_to(HERE).as_posix(),
       seed=150000000,event=event,scope='Logged finite-branch predictions, not realized task saving'),indent=2),encoding='utf-8')
    regression=[json.loads(s) for s in (HERE/'results/regression.jsonl').read_text(encoding='utf-8').splitlines()]
    variants=[f'{value}_{cap}' for value in ('legacy','travel','cautious') for cap in ('all','one','two')]
    cases={r['variant']:r for r in regression if r['seed']==9516053}
    fig,ax=plt.subplots(figsize=(10,6),layout='constrained');left=[0.]*9
    for keys,label,color in ((('move',),'Walking','#527d9e'),(('measure','switch'),'Sensing + switching','#d29242'),(('optical','laser'),'Clearing','#3b9c8d')):
        values=[sum(cases[v]['cost_seconds'][k] for k in keys) for v in variants]
        ax.barh(variants,values,left=left,label=label,color=color)
        left=[x+y for x,y in zip(left,values)]
    for i,v in enumerate(variants):ax.text(left[i]+8,i,f'{left[i]:.1f}s / {cases[v]["measure_count"]} measurements',va='center',fontsize=8)
    ax.invert_yaxis();ax.set_xlim(0,max(left)*1.28);ax.legend(loc='lower right',fontsize=9)
    ax.set(xlabel='Actual virtual task seconds',title='Historical counterexample: seed 9516053, 16 clustered sources\nFewer measurements can mean substantially more walking')
    fig.savefig(HERE/'figures/historical_costs.png',dpi=160);plt.close(fig)

if __name__=='__main__':main()
