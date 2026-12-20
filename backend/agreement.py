"""Complete-case agreement. Always report the contributing sample count."""
from collections import Counter
from math import isclose
from statistics import mean


def kappa(observed, expected):
    if isclose(expected,1): return None
    return (observed-expected)/(1-expected)


def agreement(metric, matrix, n):
    kind = metric['scheme']['kind']
    result = dict(metric=metric['name'],n=len(matrix),reviewers=n,exact=None,method='—',value=None,weighted=None)
    if not matrix or n<2: return result
    result['exact'] = mean(len(set(row))==1 for row in matrix)
    if kind=='numeric':
        # Two-way, single measurement, absolute agreement ICC(A,1).
        if len(matrix)<2: return result
        scores = [[float(x) for x in row] for row in matrix]
        subjects = list(map(mean,scores))
        raters = list(map(mean,zip(*scores)))
        center = mean(subjects)
        k = len(scores)
        msr = n*sum((s-center)**2 for s in subjects)/(k-1)
        msc = k*sum((r-center)**2 for r in raters)/(n-1)
        mse = sum((x-subjects[i]-raters[j]+center)**2 for i,row in enumerate(scores)
                  for j,x in enumerate(row))/((k-1)*(n-1))
        denominator = msr+(n-1)*mse+n*(msc-mse)/k
        result.update(method='ICC(A,1)',value=(msr-mse)/denominator if denominator else None)
    elif kind not in ('multi','rubric'):
        if n==2:
            left,right = map(Counter,zip(*matrix))
            expected = sum(left[x]*right[x] for x in left)/len(matrix)**2
            result.update(method='Cohen κ',value=kappa(result['exact'],expected))
            if kind=='level':
                order = {str(o['value']):i for i,o in enumerate(metric['scheme']['options'])}
                observed = mean(abs(order[a]-order[b]) for a,b in matrix)
                chance = sum(left[a]*right[b]*abs(order[a]-order[b]) for a in left for b in right)/len(matrix)**2
                result['weighted'] = 1-observed/chance if chance else None
                observed2=mean((order[left_value]-order[right_value])**2 for left_value,right_value in matrix)
                chance2=sum(left[first]*right[second]*(order[first]-order[second])**2 for first in left for second in right)/len(matrix)**2
                result['quadratic']=1-observed2/chance2 if chance2 else None
        else:
            counts = Counter(x for row in matrix for x in row)
            expected = sum((v/(len(matrix)*n))**2 for v in counts.values())
            observed = mean(sum(v*(v-1) for v in Counter(row).values())/(n*(n-1)) for row in matrix)
            result.update(method='Fleiss κ',value=kappa(observed,expected))
    return result


def summarize(p, tasks, results):
    metrics, differences, details, adopted = [], [], [], []
    for m in p['metrics']:
        matrix = []
        for t in tasks:
            code = t.get('code',t['id'])
            assigned = [r for r in results if code in r['scores']]
            ratings = [r['scores'][code]['ratings'].get(m['id'],{}) for r in assigned]
            raw = [r.get('value') for r in ratings]
            for r, rating in zip(assigned,ratings):
                details.append(dict(sample_id=t['sample_id'],response_id=t['response_id'],metric=m['name'],
                                    reviewer=r['reviewer'],seconds=r['scores'][code].get('seconds'),value=rating.get('value'),reason=rating.get('reason','')))
            if not raw: continue
            values = [tuple(sorted(map(str,v))) if isinstance(v,list) else
                      float(v) if m['scheme']['kind']=='numeric' and v not in (None,'','na','unknown') else str(v)
                      for v in raw]
            if len(assigned)==len(results) and all(v not in (None,'','na','unknown',[]) for v in raw):
                matrix.append(values)
            key = code+':'+m['id']
            decision = p.get('decisions',{}).get(key)
            conflict = len(set(values))>1
            if conflict:
                differences.append(dict(key=key,task=t['id'],sample=t['sample_id'],response=t['response_id'],
                                        metric=m['name'],reviewers=[r['reviewer'] for r in assigned],values=raw,reasons=[r.get('reason','') for r in ratings],decision=decision))
            adopted.append(dict(sample_id=t['sample_id'],response_id=t['response_id'],metric_id=m['id'],metric=m['name'],
                                value=decision['value'] if decision else None if conflict else raw[0],
                                basis='仲裁' if decision else '待仲裁' if conflict else '一致' if len(raw)>1 else '单人'))
        metrics.append(agreement(m,matrix,len(results)))
    return dict(metrics=metrics,differences=differences,details=details,adopted=adopted)
