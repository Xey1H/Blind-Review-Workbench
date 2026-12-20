"""Exploratory, post-release analysis. The sampling unit is a distinct question."""
from collections import Counter, defaultdict
from itertools import combinations
from math import exp, lgamma, log, sqrt
from statistics import mean

import numpy as np
if __package__:
    from fastapi import HTTPException
    from .storage import effective
    from .version import VERSION
    from .advanced import describe, paired, holm, friedman


def sign_test(up,down):
    n=up+down
    if not n: return None
    x=min(up,down)
    if x==n//2: return 1.
    tail=exp(lgamma(n+1)-lgamma(x+1)-lgamma(n-x+1)-n*log(2))
    total=tail
    for i in range(x,0,-1):
        tail*=i/(n-i+1)
        total+=tail
        if tail<1e-15*total: break
    return min(1.,2*total)


def interval(values):
    if len(values)<2: return [None,None]
    rng=np.random.default_rng(2026)
    values=np.array(values,dtype=float)
    # Bound working memory for long studies.
    estimates=np.concatenate([rng.choice(values,(50,len(values))).mean(axis=1) for _ in range(40)])
    return np.quantile(estimates,[.025,.975]).tolist()


def wilson(w,n):
    if not n: return [None,None]
    z=1.95996398454
    center=(w+z*z/2)/(n+z*z)
    half=z*sqrt(w*(1-w/n)+z*z/4)/(n+z*z)
    return [max(0.,center-half),min(1.,center+half)]


def source(t,side='A'):
    if 'response_b' in t:
        return t.get('source_answer_b' if side=='B' else 'source_answer') or ''
    raw=t.get('raw',{})
    if t.get('multi_answer'): return t['source_answer']
    for k,v in raw.items():
        if str(k).strip().lower() in ('model','model_id','model_name','模型名称','模型','模型名') and v:
            return str(v)
    field=t.get('source_answer','')
    if field.lower() not in ('response','answer','output','prediction','generated_text','模型回答',''): return field
    return t.get('source_id') or field


def rankings(rows):
    """Regularized Bradley–Terry log abilities. Only rank connected decisive comparisons."""
    result=[]
    for metric in sorted({r['metric'] for r in rows}):
        games=[r for r in rows if r['metric']==metric and r['wins']+r['losses']]
        names=sorted({r[k] for r in games for k in ('left','right')})
        n=len(names)
        if not 3<=n<=50: continue
        graph=defaultdict(set)
        for r in games:
            graph[r['left']].add(r['right'])
            graph[r['right']].add(r['left'])
        connected={names[0]}
        for _ in range(n-1):
            connected.update(set().union(*(graph[x] for x in connected)))
        if len(connected)!=n: continue
        # L2 penalty avoids infinite scores when one model wins every comparison.
        ability=np.zeros(n)
        index={name:i for i,name in enumerate(names)}
        for _ in range(60):
            grad=-ability.copy()
            info=np.eye(n)
            for r in games:
                i,j=index[r['left']],index[r['right']]
                count=r['wins']+r['losses']
                prob=1/(1+exp(ability[j]-ability[i]))
                weight=count*prob*(1-prob)
                residual=r['wins']-count*prob
                grad[i]+=residual
                grad[j]-=residual
                info[i,i]+=weight
                info[j,j]+=weight
                info[i,j]-=weight
                info[j,i]-=weight
            step=np.linalg.solve(info,grad)
            ability+=step
            if max(abs(step))<1e-9: break
        for i in np.argsort(-ability):
            result.append(dict(metric=metric,model=names[i],rank=1+int(sum(ability>ability[i]+1e-8)),
                               ability=float(ability[i])))
    return result


def report(p,tasks,team):
    if not p.get('revealed_at') or p.get('assignment'):
        raise HTTPException(409,'完成揭盲后才能比较模型')
    by_key={(r['sample_id'],r['response_id'],r['metric_id']):r['value'] for r in team['adopted']}
    counts=Counter(m['name'] for m in p['metrics'])
    grouped=defaultdict(lambda:defaultdict(list))
    preferences=defaultdict(lambda:defaultdict(list))
    errors=Counter()
    excluded=0
    for t in tasks:
        if t.get('control'): continue
        a,b=source(t),source(t,'B')
        sid=t['sample_id']
        review=effective(t)
        if not a:
            excluded+=1
            continue
        for m in p['metrics']:
            v=by_key.get((sid,t['response_id'],m['id'])) if team['reviewers'] else review.get('ratings',{}).get(m['id'],{}).get('value')
            if v in (None,'','na','unknown',[]): continue
            kind=m['scheme']['kind']
            label=m['name'] if counts[m['name']]==1 else f"{m['name']} ({m['id']})"
            if kind=='ab' and t.get('response_b') and b and a!=b:
                left,right=sorted([a,b])
                outcome=a if v=='A' else b if v=='B' else None
                preferences[label,left,right][sid].append('left' if outcome==left else 'right' if outcome==right else 'tie' if v=='tie' else 'neither')
            elif not t.get('response_b') and kind in ('numeric','level','binary'):
                try:
                    score=float(v) if kind!='binary' else {'yes':1.,'no':0.}[v]
                except (KeyError,ValueError,TypeError): continue
                grouped[label,kind,a][sid].append(score)
        for r in team['reviews'].get(t.get('code',t['id']),[]) if team['reviewers'] else [review]:
            for mark in r.get('annotations') or []:
                model=b if mark.get('answer')=='B' else a
                errors[model,mark.get('type','其他'),mark.get('severity','未指定')]+=1
    if len({k[2] for k in grouped})>50:
        raise HTTPException(422,'组别超过 50 个，请检查模型字段是否误用了逐条唯一编号')
    stats,pairs,ab,distribution,overall=[],[],[],[],[]
    matrix=defaultdict(dict)
    for (metric,kind,model),samples in sorted(grouped.items()):
        sample_means={sid:mean(x) for sid,x in samples.items()}
        values=list(sample_means.values())
        matrix[metric,kind][model]=sample_means
        ci=wilson(sum(values),len(values)) if kind=='binary' and all(v in (0,1) for v in values) else interval(values)
        stats.append(dict(metric=metric,model=model,n=len(values),mean=mean(values),low=ci[0],high=ci[1],kind=kind,**describe(values)))
        for value,n in sorted(Counter(values).items()):
            distribution.append(dict(metric=metric,model=model,value=value,n=n))
    for (metric,kind),cols in matrix.items():
        if len(cols)>50:
            raise HTTPException(422,'组别超过 50 个，请检查模型字段是否误用了逐条唯一编号')
        if len(cols)>=3 and kind in ('numeric','level'):
            complete=sorted(set.intersection(*(set(column) for column in cols.values())))
            if len(complete)>1:overall.append(dict(metric=metric,**friedman([[cols[model][key] for model in sorted(cols)] for key in complete])))
        for left,right in combinations(sorted(cols),2):
            common=sorted(cols[left].keys() & cols[right].keys())
            if not common: continue
            diff=[cols[left][i]-cols[right][i] for i in common]
            up,down=sum(v>0 for v in diff),sum(v<0 for v in diff)
            lo,hi=interval(diff)
            pairs.append(dict(metric=metric,left=left,right=right,n=len(diff),delta=mean(diff),
                              low=lo,high=hi,nonzero=up+down,p=sign_test(up,down),
                              **paired([cols[left][key] for key in common],[cols[right][key] for key in common],kind)))
    holm(pairs)
    for (metric,left,right),samples in sorted(preferences.items()):
        results=Counter(v[0] for v in samples.values() if len(v)==1)
        excluded+=sum(len(v)>1 for v in samples.values())
        wins,losses=results['left'],results['right']
        n=wins+losses
        lo,hi=wilson(wins,n)
        ab.append(dict(metric=metric,left=left,right=right,wins=wins,losses=losses,ties=results['tie'],
                       neither=results['neither'],rate=wins/n if n else None,low=lo,high=hi,p=sign_test(wins,losses)))
    valid=sorted((r for r in pairs+ab if r['p'] is not None),key=lambda r:r['p'])
    adj=0.
    for i,r in enumerate(valid):
        adj=max(adj,min(1.,r['p']*(len(valid)-i)))
        r['adjusted']=adj
    annotations=[dict(model=k[0],category=k[1],severity=k[2],count=n) for k,n in errors.most_common()]
    author_count=p.get('reviewer_count') or len(team['reviewers']) or 1
    metrics='、'.join(m['name'] for m in p['metrics'])
    methods=(f"使用 BioReview {VERSION} 分析 {len(tasks)} 条评审任务，指标为{metrics}。"
             f"分析使用 {author_count} 位评审者的"+('独立回传评价，分歧取仲裁值。' if team['reviewers'] or p.get('reviewer_count') else '本地人工评价，复核优先。')+
             "按样本编号匹配问题，每个模型在同一问题上的重复数值取均值。排除未评分、不适用和无法判断。"
             "均值与配对均值差采用按问题重抽样的百分位法估计 95% 区间（2000 次，种子 2026），二元比例与胜率采用 Wilson 区间。"
             "两两比较采用双侧精确符号检验，零差值不计入检验。A/B 胜率只计算分出胜负的任务。所有有效检验采用 Holm 校正。")
    if any(x.get('balance_ab') for x in p.get('imports',[])): methods+=' A/B 任务包含按批次平衡的随机位置分配。'
    if p.get('allocation'): methods+=' 采用分组任务包，按实际共同评价的任务计算两人一致性。'
    methods+=' 通过匿名编号展示回答，完成评审后揭盲。'
    names=sorted(set(r['method'] for r in team['metrics'] if r['method']!='—'))
    if names: methods+=' 一致性方法为'+'、'.join(names)+'。'
    ranking=rankings(ab)
    if ranking: methods+=' 排序使用 Bradley–Terry 模型，仅纳入有胜负且比较图连通的结果，采用 L2 惩罚（系数 1），报告相对对数强度。'
    if p.get('demo')=='starter':
        methods='本练习使用虚构材料和预填示范评分，仅展示分析流程。'+methods
    return dict(overall=overall,stats=stats,pairs=pairs,ab=ab,ranking=ranking,errors=annotations,distribution=distribution,methods=methods,excluded=excluded)
