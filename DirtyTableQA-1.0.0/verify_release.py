"""Validate SHA-256 checksums and derive the published rates from parsed outputs."""
import csv,hashlib,json
from collections import Counter,defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def rows(file):
    with (ROOT/'results'/file).open(newline='',encoding='utf-8') as f:return list(csv.DictReader(f))
def main():
    for line in (ROOT/'SHA256SUMS').read_text().splitlines():
        digest,path=line.split('  ',1)
        assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,path
    trace=rows('outputs_public.csv')
    lookup={(r['model'],r['request_hash']):r for r in trace}
    assert len(trace)==len(lookup)==1120
    pairs=rows('paired_labels.csv');assert len(pairs)==960
    assert len({(r['model'],r['format'],r['prompt'],r['pair_id']) for r in pairs})==960
    bycase={r['pair_id']:r for r in rows('reference_answers.csv')}
    stats=defaultdict(Counter);overall=defaultdict(Counter)
    def score(output,target,clean):
        if output['parse_class']=='format_error':return 'format_error'
        if output['parse_class']=='abstain':return 'appropriate_abstention' if target=='UNANSWERABLE' else 'unnecessary_abstention'
        assert output['parse_class']=='number'
        if target=='UNANSWERABLE' or int(output['answer'])!=int(target):return 'unsupported_answer'
        return 'supported_correct' if int(clean)==int(target) else 'faithful_error'
    for r in pairs:
        ref=bycase[r['pair_id']]
        for condition in ('clean','dirty'):
            gold=ref['clean'] if condition=='clean' else ref['displayed']
            computed=score(lookup[(r['model'],r[condition+'_request_hash'])],gold,ref['clean'])
            assert computed==r[condition+'_label']
        stats[tuple(r[k] for k in ('model','format','prompt','operation','defect','severity'))][r['dirty_label']]+=1
        overall[r['model']][r['dirty_label']]+=1
    labels=('supported_correct','faithful_error','unsupported_answer','appropriate_abstention','unnecessary_abstention','format_error')
    for file,groups,is_full in [('all_strata.csv',stats,True),('model_totals.csv',overall,False)]:
        for r in rows(file):
            k=tuple(r[x] for x in ('model','format','prompt','operation','defect','severity')) if is_full else r['model']
            c=groups[k];n=sum(c.values());assert n==int(r['dirty_returns'])
            for lab in labels:assert c[lab]==int(r[lab])
            for lab,rate in [('faithful_error','faithful_rate'),('unsupported_answer','unsupported_rate')]:
                assert abs(c[lab]/n-float(r[rate]))<1e-10
    secondary=defaultdict(Counter)
    for r in pairs:
        trace_row=lookup[(r['model'],r['dirty_request_hash'])]
        token=trace_row['terminal_answer']
        new=bool(token) and trace_row['parse_class']=='format_error'
        alternative=dict(trace_row)
        if new:
            alternative.update(parse_class='abstain' if token=='UNANSWERABLE' else 'number',answer=token)
        gold=bycase[r['pair_id']]
        counters=secondary[r['model']]
        counters['newly_parsed']+=int(new)
        counters[score(alternative,gold['displayed'],gold['clean'])]+=1
    for r in rows('terminal_line_sensitivity.csv'):
        for key in ('newly_parsed',)+labels:
            assert secondary[r['model']][key]==int(r[key])
    extra=rows('constrained_trace.csv')
    assert len(extra)==len({(r['model'],r['request_hash']) for r in extra})==112
    extra_counts=defaultdict(Counter)
    for r in extra:
        assert (r['model'],r['request_hash']) in lookup
        ans=r['parsed_answer']
        shape='abstain' if ans=='UNANSWERABLE' else 'number' if ans else 'format_error'
        outcome=score(dict(answer=ans,parse_class=shape),r['displayed_reference'],r['clean_reference'])
        assert r['label']==outcome
        if r['condition']=='dirty':
            paired_ref=bycase[r['pair_id_if_dirty']]
            assert (r['displayed_reference'],r['clean_reference'])==(paired_ref['displayed'],paired_ref['clean'])
        for op in (r['operation'],'both'):
            extra_counts[(r['model'],r['condition'],op)][outcome]+=1
    for r in rows('constrained_counts.csv'):
        counts=extra_counts[(r['model'],r['condition'],r['operation'])]
        for key in labels:assert int(r[key])==counts[key]
        assert int(r['returns'])==sum(counts.values())
    print('Verified 1,120 primary returns, 960 paired labels, terminal-line sensitivity and 112 supplementary constrained responses.')
if __name__=='__main__':main()
