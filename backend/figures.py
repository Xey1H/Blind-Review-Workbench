from html import escape
from collections import defaultdict

TITLES={'means':('均值与 95% 区间','Mean and 95% CI'),'heatmap':('模型 × 指标','Model × metric'),
        'box':('评分分布 · 等级占比与箱线图','Ratings · Likert shares and boxplots'),'matrix':('胜率 / 平局率','Win / tie rate'),
        'errors':('错误与安全事件','Errors and safety events'),'forest':('配对效应与一致性','Paired effects and agreement')}


def figures(data,english=False,width=960,font=14):
    width=max(720,min(2400,width));font=max(10,min(22,font));step=font*2.6
    blue='#2563eb';orange='#c65d21';ink='#17243b'
    output={}
    def text(horizontal,vertical,label,anchor='start',color=ink):
        parts.append(f'<text x="{horizontal}" y="{vertical}" text-anchor="{anchor}" fill="{color}">{escape(str(label))}</text>')
    def rect(horizontal,vertical,length,height,color):
        parts.append(f'<rect x="{horizontal}" y="{vertical}" width="{max(length,0)}" height="{height}" fill="{color}"/>')
    def interval(low,high,center,vertical,box=None):
        if low is not None and high is not None:
            rect(axis(low),vertical,axis(high)-axis(low),2,ink)
            for edge in (low,high):rect(axis(edge)-1,vertical-5,2,11,ink)
        if box:rect(axis(box[0]),vertical-9,axis(box[1])-axis(box[0]),18,'#93c5fd')
        rect(axis(center)-3,vertical-6,6,14,blue)
    for kind,title in TITLES.items():
        parts=[];height=step*1.6
        text(20,step,title[int(english)])
        if kind in ('heatmap','matrix'):
            cells={};labels=[];columns=[]
            if kind=='heatmap':
                for row in data['stats']:
                    cells[row['model'],row['metric']]=(row['mean'],f"{row['mean']:.2f}")
            else:
                for row in data['ab']:
                    total=row['wins']+row['losses']+row['ties']+row['neither']
                    if not total:continue
                    for first,second,wins in [('left','right','wins'),('right','left','losses')]:
                        rate=row[wins]/total
                        cells[row['metric']+' · '+row[first],row[second]]=(rate,f"{rate:.0%} / {row['ties']/total:.0%}")
            if not cells:continue
            labels=sorted({key[0] for key in cells});columns=sorted({key[1] for key in cells})
            cell=max(font*8,width*.68/len(columns))
            canvas=width*.3+cell*len(columns)+12
            for index,column in enumerate(columns):
                text(width*.3+cell*(index+.5),height+font,column[:13],'middle')
                values=[value for (model,key),(value,_) in cells.items() if key==column]
                lower,upper=(0,1) if kind=='matrix' else (min(values),max(values))
                for offset,model in enumerate(labels):
                    if (model,column) not in cells:continue
                    value,label=cells[model,column];ratio=(value-lower)/(upper-lower) if upper>lower else .5
                    vertical=height+(offset+1)*step
                    rect(width*.3+cell*index,vertical,cell-2,step-2,['#eff6ff','#bfdbfe','#93c5fd','#2563eb','#1e3a8a'][round(ratio*4)])
                    text(width*.3+cell*(index+.5),vertical+.65*step,label,'middle','#ffffff' if ratio>=.625 else ink)
            for index,model in enumerate(labels):text(14,height+(index+1.65)*step,model[:28])
            height+=step*(len(labels)+1)
        elif kind=='box' and any(row['kind']=='level' for row in data['stats']):
            canvas=width
            levels={(row['model'],row['metric']) for row in data['stats'] if row['kind']=='level'}
            segments=defaultdict(list)
            for row in data['distribution']:
                key=row['model'],row['metric']
                if key in levels:segments[key].append((row['value'],row['n']))
            score_index={metric:{score:index for index,score in enumerate(sorted({value for (_,name),entries in segments.items() if name==metric for value,_ in entries}))} for metric in {name for _,name in levels}}
            palette=['#1e3a8a','#2563eb','#93c5fd','#dbeafe','#fed7aa','#fb923c','#9a3412']
            for (model,metric),values in segments.items():
                text(14,height+font,(model+' · '+metric)[:30]);cursor=width*.36
                total=sum(count for _,count in values)
                for score,count in values:
                    length=width*.62*count/total
                    index=round(6*score_index[metric][score]/max(1,len(score_index[metric])-1))
                    rect(cursor,height,length,step*.75,palette[index])
                    parts.append(f'<title>{score:g}: {count/total:.1%}</title>')
                    if length>font*5:text(cursor+length/2,height+font*1.3,f'{score:g}: {count/total:.0%}','middle','#ffffff' if index in (0,1,6) else ink)
                    cursor+=length
                height+=step
            for row in data['stats']:
                if row['kind']!='numeric':continue
                low=row['minimum'];span=row['maximum']-low or 1
                axis=lambda value:width*(.36+.62*(value-low)/span)
                text(14,height+font,(row['model']+' · '+row['metric'])[:30]);interval(low,row['maximum'],row['median'],height+font*.65,(row['q1'],row['q3']))
                height+=step
        elif kind=='errors':
            canvas=width
            entries=[(row['model'],row['category']+' · '+row['severity'],row['count']) for row in data['errors']]
            entries.extend((row['model'],'Severe / N' if english else '红线 / 总数',row['severe']) for row in data['safety'])
            if not entries:continue
            maximum=max(1,max(entry[2] for entry in entries))
            for model,label,count in entries:
                text(14,height+font,(model+' · '+label)[:36]);rect(width*.44,height,width*.46*count/maximum,font,orange);text(width*.92,height+font,count);height+=step
        else:
            canvas=width
            rows=data['stats'] if kind!='forest' else [row for row in data['pairs']+data['agreement'] if row.get('delta',row.get('alpha')) is not None]
            if kind=='forest':
                rows.extend(dict(row,delta=row['exact'],metric='= · '+row['metric']) for row in data.get('reviewer_pairs',[]))
                rows.extend(dict(row,metric=row['group']+' · '+row['metric']) for row in data.get('subgroup_pairs',[]))
            if not rows:continue
            values=[value for row in rows for key,value in row.items() if key in ('low','high','mean','minimum','maximum','delta','alpha') and value is not None]
            lower=min([0,*values]);upper=max([1,*values]);axis=lambda value:width*(.39+.47*(value-lower)/(upper-lower))
            rect(axis(0),height,1,len(rows)*step,'#93c5fd')
            for row in rows:
                model=row.get('model') or ' / '.join(filter(None,[row.get('left'),row.get('right')]))
                text(14,height+font,(model+' · '+row['metric'])[:35])
                if kind=='box':
                    value=row['median'];interval(row['minimum'],row['maximum'],value,height+font*.65,(row['q1'],row['q3']))
                else:
                    value=row.get('mean',row.get('delta',row.get('alpha')));interval(row['low'],row['high'],value,height+font*.65)
                significant=row.get('test_holm',1)<.05 or kind=='means' and any(pair['metric']==row['metric'] and model in (pair['left'],pair['right']) and pair.get('test_holm',1)<.05 for pair in data['pairs'])
                text(width*.88,height+font,f'{value:.3g}'+(' *' if significant else ''));height+=step
            if kind in ('means','forest'):
                text(14,height+font,'* Holm p < 0.05');height+=step
            text(axis(lower),height+font,f'{lower:.3g}');text(axis(upper),height+font,f'{upper:.3g}','end');height+=step
        output[kind]=f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas}" height="{height+10}" font-family="Arial, sans-serif" font-size="{font}"><rect width="100%" height="100%" fill="white"/>'+''.join(parts)+'</svg>'
    return output
