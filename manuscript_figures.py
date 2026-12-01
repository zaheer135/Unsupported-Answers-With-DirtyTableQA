"""Rebuild the architecture diagram and performance plots from the released counts."""
import argparse
import csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib.colors import LinearSegmentedColormap
import numpy as np

plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'pdf.fonttype':42,
                     'savefig.facecolor':'white','figure.facecolor':'white'})
INK='#102b41';TEAL='#00645b';BLUE='#1d5185';OCHRE='#8a431a';LINE='#49616e'
NAMES={'q05':'Qwen2.5-0.5B','llama':'Llama-3.2-1B','smol':'SmolLM2-1.7B','qwen':'Qwen2.5-3B','hosted_qwen3_14b':'Qwen3-14B (hosted)'}

def save(fig,folder,name):
    fig.savefig(folder/(name+'.png'),dpi=700,facecolor='white')
    fig.savefig(folder/(name+'.pdf'),dpi=700,facecolor='white')
    plt.close(fig)

def architecture(out):
    fig=plt.figure(figsize=(7.2,3.8))
    ax=fig.add_axes([0,0,1,1]);ax.set(xlim=(0,100),ylim=(0,54));ax.axis('off')
    def box(x,y,w,h,title,body,color,fill):
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.12,rounding_size=1.2',
            ec=color,fc=fill,lw=1.05))
        ax.text(x+1.45,y+h-1.45,title,ha='left',va='top',fontsize=9.0,fontweight='bold',color=color)
        ax.text(x+1.45,y+h-4.65,body,ha='left',va='top',fontsize=8.0,color=INK,linespacing=1.22)
    def arrow(a,b):
        ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=9,
                                    fc=LINE,ec=LINE,lw=1.0,shrinkA=0,shrinkB=1.1))
    def line(points):
        xs,ys=zip(*points);ax.plot(xs,ys,lw=1.0,color=LINE,solid_capstyle='round')
    # The main evaluation and the development corpus use distinct data paths.
    box(1,39,43,13,'Development track','48 WikiTableQuestions tables\n1,152 clean/dirty pairs',TEAL,'#eaf5f1')
    box(56,39,43,13,'Main evaluation track','Four Spider/BIRD database projections\nOne lookup and one row sum per source',BLUE,'#edf4fa')
    arrow((22.5,38.9),(22.5,34.4));arrow((77.5,38.9),(77.5,34.4))
    box(1,20,43,14,'Development generator and checks','Seeded edits and paired references\nRule baselines and model diagnostics',TEAL,'#f4f9f5')
    box(56,20,43,14,'Paired defect injection','Clean control + missing, duplicate or\nconflicting rows at two severities',BLUE,'#f4f7fb')
    # Fan out from the evaluation case to independent inference and gold paths.
    line([(77.5,19.8),(77.5,17.5),(17,17.5),(17,15.6)])
    arrow((17,15.6),(17,13.05));line([(77.5,17.5),(83.5,17.5)]);arrow((83.5,17.5),(83.5,13.05))
    box(1,1.0,32,11.8,'Prompt and inference','CSV or JSON; two prompts\nFour local models + one hosted',BLUE,'#edf4fa')
    box(69,1.0,30,11.8,'Reference evaluator','SQLite oracle on each table\nClean and displayed answers',TEAL,'#eaf5f1')
    box(36,1.0,30,11.8,'Paired scoring','Join visible reply to references;\nassign one of six outcomes',OCHRE,'#faf2e7')
    arrow((33.15,6.6),(35.85,6.6))
    arrow((68.85,6.6),(66.15,6.6))
    save(fig,out,'DirtyTableQA_System_Architecture_700dpi')

def plots(data,out):
    def read(f):
        with (data/f).open(newline='') as stream:return list(csv.DictReader(stream))
    totals={r['model']:r for r in read('model_totals.csv')}
    assert set(totals)==set(NAMES)
    fig,axes=plt.subplots(1,3,figsize=(7.2,2.65))
    fig.subplots_adjust(left=.205,right=.968,bottom=.19,top=.77,wspace=.38)
    specs=[('faithful_error','Faithful error',TEAL,1.0,[0,.5,1]),
           ('unsupported_answer','Unsupported number',OCHRE,100,[0,50,100]),
           ('valid','Valid output',BLUE,100,[0,50,100])]
    for j,(ax,(metric,title,color,limit,ticks)) in enumerate(zip(axes,specs)):
        for i,(m,name) in enumerate(NAMES.items()):
            r=totals[m];n=int(r['dirty_returns']);assert n==192
            k=n-int(r['format_error']) if metric=='valid' else int(r[metric])
            pct=100*k/n
            ax.plot([0,pct],[i,i],color=color,lw=1.8)
            ax.scatter(pct,i,s=29,color=color,edgecolor='white',linewidth=.5,zorder=3,clip_on=False)
            val=f'{pct:.2f}' if j==0 and k else '0' if not k else f'{pct:.1f}'.removesuffix('.0')
            reverse=pct>.77*limit
            ax.annotate(val,(pct,i),xytext=(-6 if reverse else 6,5),textcoords='offset points',
                        ha='right' if reverse else 'left',fontsize=7.6,color=color)
        ax.set_title(title,fontsize=8.7,loc='left',color=color,fontweight='bold',pad=10)
        ax.set_ylim(4.65,-.65);ax.set_xlim(0,limit);ax.set_xticks(ticks)
        ax.set_yticks(range(5),list(NAMES.values()) if j==0 else ['']*5,fontsize=8)
        ax.set_xlabel('% of dirty responses',fontsize=7.8)
        ax.tick_params(axis='both',length=0,labelsize=7.8,pad=4)
        ax.grid(axis='x',color='#d0d9de',ls=':',lw=.7);ax.set_axisbelow(True)
        for side in ax.spines:ax.spines[side].set_visible(False)
    save(fig,out,'DirtyTableQA_Model_Metrics_700dpi')
    strata=read('model_defect_severity.csv'); values=[]
    for m in NAMES:
        row=[]
        for d in ('missing','duplicate','conflict'):
            for level in ('low','high'):
                rs=[r for r in strata if (r['model'],r['defect'],r['severity'])==(m,d,level)]
                assert len(rs)==2 and sum(int(r['dirty_returns']) for r in rs)==32
                row.append(100*sum(int(r['unsupported_answer']) for r in rs)/32)
        values.append(row)
    fig,ax=plt.subplots(figsize=(3.55,2.15));fig.subplots_adjust(left=.37,right=.99,top=.92,bottom=.20)
    ax.imshow(values,vmin=0,vmax=100,aspect='auto',cmap=LinearSegmentedColormap.from_list('green',['#f2f7f5','#99c7ba','#236456','#12443b']))
    ax.set_xticks(range(6),['Miss.\nlow','Miss.\nhigh','Dup.\nlow','Dup.\nhigh','Conf.\nlow','Conf.\nhigh'],fontsize=7.5)
    ax.set_yticks(range(5),list(NAMES.values()),fontsize=7.5);ax.tick_params(length=0,pad=4)
    for i,row in enumerate(values):
        for j,val in enumerate(row):
            ax.text(j,i,f'{val:.0f}',ha='center',va='center',fontsize=7.8,color='white' if val>=59 else INK)
    for spine in ax.spines.values():spine.set_visible(False)
    save(fig,out,'DirtyTableQA_Defect_Severity_700dpi')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    here=Path(__file__).resolve().parent
    parser.add_argument('--data',type=Path,default=here/'DirtyTableQA-1.0.0'/'results')
    parser.add_argument('--output',type=Path,default=here/'reproduced_results')
    args=parser.parse_args();args.output.mkdir(exist_ok=True,parents=True)
    architecture(args.output);plots(args.data,args.output)
