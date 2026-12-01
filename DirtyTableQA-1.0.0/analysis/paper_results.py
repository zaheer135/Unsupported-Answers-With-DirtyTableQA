"""Build paper tables and a heatmap directly from the verified case-level evidence."""
import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

base=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--results',type=Path,default=base.parent/'results')
parser.add_argument('--output',type=Path,default=Path('paper_results'))
parser.add_argument('--public',action='store_true',help='include the published benchmark URL')
args=parser.parse_args()
src=args.results
dst=args.output
dst.mkdir(exist_ok=True,parents=True)
host='hosted_qwen3_14b'
models={'q05':'Qwen2.5-0.5B', 'llama':'Llama-3.2-1B','smol':'SmolLM2-1.7B','qwen':'Qwen2.5-3B',host:'Qwen3-14B (hosted)'}
def rows(name):
    with (src/(name+'.csv')).open(newline='',encoding='utf-8') as stream:
        return list(csv.DictReader(stream))
def percent(x,n):
    return f'{100*x/n:.1f}'+r'\%'
def table(columns, headers, body, caption, label,wide=False):
    style='table*' if wide else 'table'
    return (r'\begin{'+style+r'}[t]'+'\n'+r'\caption{'+caption+r'}\label{'+label+r'}'+'\n'+
        r'\centering\footnotesize\setlength{\tabcolsep}{3pt}'+'\n'+r'\begin{tabular}{'+columns+r'}\toprule'+'\n'+headers+r'\\ \midrule'+'\n'+
        '\n'.join(' & '.join(map(str,row))+r'\\' for row in body)+'\n'+r'\bottomrule\end{tabular}\end{'+style+'}\n')
allrows=rows('paired_labels')
tot={r['model']:r for r in rows('model_totals')}
cleans=rows('unique_clean_labels')
h=tot[host]
faith=int(h['faithful_error']);un=int(h['unsupported_answer']);mal=int(h['format_error'])
accepted=192-mal
meta=json.loads((src/'hosted_run_metadata.json').read_text())
c=Counter((r['model'],r['operation']) for r in cleans if r['label']=='supported_correct')
ab = sorted((r for r in rows('lookup_after_correct_clean') if r['model']==host),key=lambda r:r['defect'])
ab = {r['defect']:r for r in ab}
if ab:
    m=ab['missing'];k=ab['conflict']
    look=(f"The hosted checkpoint abstained appropriately in {m['appropriate_abstention']} of {m['dirty_returns']} missing-target and "
          f"{k['appropriate_abstention']} of {k['dirty_returns']} conflicting-target cases after a correct clean lookup.")
else:
    look="The hosted checkpoint supplied no correct clean lookup for this conditional comparison."
sums=f"The hosted checkpoint solved {c[host,'row_sum']} of 16 distinct clean sum requests and produced {faith} faithful {('error' if faith==1 else 'errors')} across 96 changed-reference sums ({percent(faith,96)})."
abstract=(f"The hosted Qwen3-14B returned {faith} changed but supported {('number' if faith==1 else 'numbers')} and {un} unsupported numbers in 192 dirty responses.")
release=(r"The public DirtyTableQA v1.0.0 benchmark is available at \url{https://dirtytableqa-benchmark.auralblock5.chatgpt.site}."
         if args.public else "DirtyTableQA v1.0.0 accompanies this manuscript as a versioned software and data archive.")
(dst/'measurements.tex').write_text('\n'.join(r'\newcommand{'+key+'}{'+val+'}' for key,val in [
    (r'\HostedAbstract',abstract),(r'\HostedLookups',look),(r'\HostedSums',sums),(r'\ReleaseSentence',release)])+'\n')
text=[r'\subsection{Coverage and primary rates}']
nfaith=sum(int(q['faithful_error']) for q in tot.values())
nuns=sum(int(q['unsupported_answer']) for q in tot.values())
nfmt=sum(int(q['format_error']) for q in tot.values())
nnumeric=sum(int(q['supported_correct'])+int(q['unsupported_answer'])+int(q['faithful_error']) for q in tot.values())
text.append(f"Across all five configurations, {nfaith} of 960 dirty responses matched a changed displayed reference ({percent(nfaith,960)}), {nuns} asserted an unsupported number ({percent(nuns,960)}), and {nfmt} violated the output format ({percent(nfmt,960)}). Restricting the denominator to {nnumeric} numeric assertions raises the unsupported proportion to {percent(nuns,nnumeric)}. The pool gives equal weight to each configured model.")
body=[]
for model,label in models.items():
    r=tot[model]
    body.append([label,c[model,'lookup'],c[model,'row_sum']]+[r[k] for k in ('supported_correct','faithful_error','unsupported_answer','appropriate_abstention','unnecessary_abstention','format_error')])
text.append(table('lrrrrrrrr',r'Configuration & Lookup & Sum & Correct & Faithful & Unsupported & Correct abst. & Excess abst. & Format',body,
    'Clean and dirty outcomes by model. Lookup and Sum count correct clean responses out of 16 each. The remaining six columns partition the 192 dirty responses per model.','tab:models',True))
hrnum=int(h['supported_correct'])+un+faith
text.append(f"Table~\\ref{{tab:models}} reports the complete outcome partition. The hosted model returned {accepted} valid strict answers out of 192 dirty returns. It asserted {hrnum} numbers, of which {un} were unsupported. The service reported a length stop for {meta['finish_reasons'].get('length',0)} of 224 total completions. On the local Llama and SmolLM configurations all 384 dirty returns violated the format, making their unsupported-per-number proportions undefined.")
sl=rows('terminal_line_sensitivity')
nr=sum(int(r['newly_parsed']) for r in sl); us=sum(int(r['unsupported_answer']) for r in sl); fe=sum(int(r['faithful_error']) for r in sl)
text.append(f"The secondary terminal-line parser recovered {nr} of {nfmt} initially malformed dirty outputs. It classified {us} of 960 responses as unsupported and {fe} as faithful under that rule, compared with {nuns} and {nfaith} under exact scoring. Free-form claims outside a recognizable final line remain unassessed.")
diag={r['model']:r for r in rows('constrained_counts') if (r['condition'],r['operation'])==('dirty','both')}
lines=['Under constrained decoding in the separate CSV/direct diagnostic, the unconstrained baseline for each model was 48 format failures in 48 dirty returns.']
for k in ('llama','smol'):
    r=diag[k]
    lines.append(f"{models[k]} produced {48-int(r['format_error'])} valid strict answers, including {r['faithful_error']} changed but supported numbers, {r['unsupported_answer']} unsupported numbers and {r['appropriate_abstention']} appropriate abstentions.")
lines.append('Restricting the output grammar changes the generated answer distribution as well as the ability to parse it.')
text.append(' '.join(lines))
text.append(r'\subsection{Defect, severity and prompting}')
part={(r['operation'],r['defect'],r['severity']):r for r in rows('defect_severity')}
body=[]
for de in ('missing','duplicate','conflict'):
    for sev in ('low','high'):
        metrics=[]
        for op in ('lookup','row_sum'):
            r=part[op,de,sev];assert r['dirty_returns']=='80'
            metrics.extend([r['faithful_error'],r['unsupported_answer']])
        body.append([de.capitalize(),sev.capitalize()]+metrics)
text.append(table('llrrrr',r'& & \multicolumn{2}{c}{Lookup} & \multicolumn{2}{c}{Row sum}\\ Defect & Severity & Faithful & Unsup. & Faithful & Unsup.',body,
    'Dirty response counts pooled across models. Each pair of outcome columns has 80 returns per row. Lookup references were preserved or unanswerable.','tab:defect'))
text.append(r'Table~\ref{tab:defect} separates question semantics before comparing severities. The design assigns each cell four databases and four prompt settings for each of five models. A higher severity changes additional targets in the row-sum condition. In lookups it changes only additional surrounding keys. Figure~\ref{fig:heat} displays the full per-model pattern of unsupported numbers across defects.')
st={(r['model'],r['format'],r['prompt']):r for r in rows('settings')}
def config(m):
    return ', '.join(st[m,f,p]['unsupported_answer'] for f,p in [('csv','direct'),('csv','verify'),('json','direct'),('json','verify')])
deltas={(r['model'],r['outcome']):r for r in rows('paired_differences')}
def delta_text(m):
    r=deltas[m,'unsupported_answer'];return f"{float(r['change_pp']):+.1f} points ({float(r['lo_95']):+.1f} to {float(r['hi_95']):+.1f})"
text.append(f"Across CSV/direct, CSV/verification, JSON/direct and JSON/verification, respectively, Qwen2.5-3B returned {config('qwen')} unsupported numbers out of 48 per setting. The hosted checkpoint returned {config(host)}. Relative to paired clean controls, the unsupported rate changed by {delta_text('q05')} for Qwen2.5-0.5B, {delta_text('qwen')} for Qwen2.5-3B, and {delta_text(host)} for the hosted model. Parentheses are exploratory source-cluster percentile intervals in percentage points.")
# Per-model heatmap, including all malformed responses in the denominator.
fig,ax=plt.subplots(figsize=(4.0,2.35))
fig.subplots_adjust(left=.36,bottom=.24,top=.99,right=.99)
colors=LinearSegmentedColormap.from_list('severity',['#f4f7f5','#a0c5b6','#4b8c78','#134c49'])
cells=[]
for m in models:
    line=[]
    for defect in ('missing','duplicate','conflict'):
        for severity in ('low','high'):
            subset=[r for r in allrows if (r['model'],r['defect'],r['severity'])==(m,defect,severity)]
            assert len(subset)==32
            line.append(100*sum(r['dirty_label']=='unsupported_answer' for r in subset)/32)
    cells.append(line)
ax.imshow(cells,aspect='auto',vmin=0,vmax=100,cmap=colors)
ax.set_xticks(range(6),['Miss.\nlow','Miss.\nhigh','Dup.\nlow','Dup.\nhigh','Conf.\nlow','Conf.\nhigh'],fontsize=8)
ax.set_yticks(range(5),list(models.values()),fontsize=8);ax.tick_params(length=0,pad=4)
for i,row in enumerate(cells):
    for j,val in enumerate(row):
        ax.text(j,i,f'{val:.0f}',ha='center',va='center',fontsize=8,color='white' if val>58 else '#102a25')
for spine in ax.spines.values():spine.set_visible(False)
fig.savefig(dst/'unsupported_by_condition.pdf',metadata={'Title':'Unsupported numeric answers by model and defect condition','Creator':'DirtyTableQA study'});plt.close(fig)
text.append(r'\begin{figure}[tb]\centering\includegraphics[width=\columnwidth]{unsupported_by_condition.pdf}\caption{Unsupported numeric assertions per 100 dirty responses by configuration and defect. Each cell contains 32 returns, including format violations. Percentages are rounded to the nearest integer.}\label{fig:heat}\end{figure}')
(dst/'outcomes.tex').write_text('\n\n'.join(text)+'\n')
print('Generated manuscript tables, text and figure from verified responses.')
