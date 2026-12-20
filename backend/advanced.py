import math
from collections import Counter, defaultdict
from itertools import combinations
import numpy as np


def ranks(values):
    values=np.asarray(values,float)
    order=np.argsort(values)
    _,counts=np.unique(values,return_counts=True)
    result=np.empty(len(values))
    result[order]=np.repeat(np.cumsum(counts)-(counts-1)/2,counts)
    return result


def describe(values):
    lower,center,upper=np.percentile(values,[25,50,75]).tolist()
    return dict(median=center,q1=lower,q3=upper,iqr=upper-lower,sd=float(np.std(values,ddof=1)) if len(values)>1 else None,
                minimum=min(values),maximum=max(values))


def wilcoxon(differences):
    nonzero=np.array([value for value in differences if value!=0],float)
    scores=ranks(abs(nonzero))
    positive=float(scores[nonzero>0].sum())
    statistic=min(positive,float(scores.sum())-positive)
    if len(scores)<=40:
        counts=Counter({0:1})
        for rank in scores:counts.update({key+int(2*rank):count for key,count in counts.items()})
        probability=min(1.,2*sum(count for key,count in counts.items() if key<=2*statistic)/2**len(scores))
    else:
        deviation=max(0.,abs(positive-scores.sum()/2)-.5)
        probability=math.erfc(deviation/math.sqrt(float(scores@scores)/2))
    return dict(test='Wilcoxon',statistic=statistic,test_p=probability,zeros=len(differences)-len(scores))


def paired(left,right,kind):
    difference=np.subtract(left,right)
    if kind=='binary':
        if not set(left+right)<={0,1}:return {}
        up,down=int(sum(difference>0)),int(sum(difference<0))
        count=up+down
        if count<25:
            probability=min(1.,2*sum(math.comb(count,key) for key in range(min(up,down)+1))/2**count)
            statistic=min(up,down)
        else:
            statistic=max(0,abs(up-down)-1)**2/count
            probability=math.erfc(math.sqrt(statistic/2))
        return dict(test='McNemar exact' if count<25 else 'McNemar corrected',statistic=statistic,test_p=probability,
                    discordant_10=up,discordant_01=down,odds_ratio=up/down if down else '∞' if up else None)
    result=wilcoxon(difference)
    if kind=='level':
        ordered=np.sort(right)
        result['cliff_delta']=float((np.searchsorted(ordered,left,'left')+np.searchsorted(ordered,left,'right')-len(right)).sum())/(len(left)*len(right))
    else:
        sd=float(difference.std(ddof=1)) if len(left)>1 else 0
        result['cohen_dz']=float(difference.mean())/sd if sd else None
    return result


def friedman(blocks):
    count,width=np.shape(blocks)
    if width<3 or count<2:return {}
    sums=np.sum([ranks(row) for row in blocks],axis=0)
    ties=sum(freq**3-freq for row in blocks for freq in Counter(row).values())
    correction=1-ties/(count*(width**3-width))
    statistic=max(0.,float(12*(sums@sums)/(count*width*(width+1))-3*count*(width+1))/correction) if correction else 0.
    half=statistic/2
    shape=(width-1)/2
    current=1 if shape.is_integer() else .5
    probability=math.exp(-half) if current==1 else math.erfc(math.sqrt(half))
    while current<shape:
        if half:probability+=math.exp(current*math.log(half)-half-math.lgamma(current+1))
        current+=1
    return dict(n=count,df=width-1,statistic=statistic,p=min(1.,probability))


def holm(rows):
    valid=sorted([row for row in rows if row.get('test_p') is not None],key=lambda row:row['test_p'])
    maximum=0.
    for index,row in enumerate(valid):
        maximum=max(maximum,min(1.,row['test_p']*(len(valid)-index)))
        row['test_holm']=maximum


def alpha(units,scale='nominal'):
    units=[[value for value in row if value is not None] for row in units]
    units=[row for row in units if len(row)>1]
    frequencies=Counter(value for row in units for value in row)
    total=sum(frequencies.values())
    if len(frequencies)<2:return None
    if scale=='nominal':
        expected=total**2-sum(freq**2 for freq in frequencies.values())
        observed=sum((len(row)**2-sum(freq**2 for freq in Counter(row).values()))/(len(row)-1) for row in units)
    else:
        scores={};cursor=0
        for value,freq in sorted(frequencies.items()):
            scores[value]=cursor+freq/2 if scale=='ordinal' else float(value)
            cursor+=freq
        center=sum(scores[value]*freq for value,freq in frequencies.items())/total
        expected=2*total*sum(freq*(scores[value]-center)**2 for value,freq in frequencies.items())
        observed=sum(2*sum((scores[left]-scores[right])**2 for left,right in combinations(row,2))/(len(row)-1) for row in units)
    return 1-(total-1)*observed/expected if expected else None


def reliability(units,scale):
    import random
    valid=[row for row in units if sum(value is not None for value in row)>1]
    estimate=alpha(valid,scale);bounds=[None,None]
    if estimate is not None and len(valid)>1:
        rng=random.Random(2026)
        samples=[alpha(rng.choices(valid,k=len(valid)),scale) for _ in range(500)]
        defined=[value for value in samples if value is not None]
        if defined:bounds=np.quantile(defined,[.025,.975]).tolist()
    return dict(n=len(valid),scale=scale,alpha=estimate,low=bounds[0],high=bounds[1])
