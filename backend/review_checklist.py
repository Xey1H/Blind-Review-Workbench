"""Read-only, blinded review snapshots shared by the live grid and Excel export."""
import math
from collections import Counter
from .review_state import author, pending
from datetime import datetime, timezone
from statistics import mean, median, variance, stdev


def missing(value):
    return value is None or value == '' or value == []


def rating_label(metric, value):
    if missing(value): return '未评分'
    if value == 'na': return '不适用'
    if value == 'unknown': return '无法判断'
    options = {str(o['value']): o['label'] for o in metric['scheme'].get('options', [])}
    if isinstance(value, list): return '、'.join(options.get(str(v), str(v)) for v in value)
    return options.get(str(value), str(value))


def build_checklist(project, tasks, basis='latest', include_drafts=False):
    rows = []
    metrics = project['metrics']
    for task in tasks:
        revised = basis == 'latest' and bool(task.get('revised_review'))
        review = (task.get('revised_review') if revised else task.get('review')) or {}
        status = review.get('status', 'unreviewed')
        rows.append({
            'id': task['id'], 'sample_id': task['sample_id'], 'response_id': task['response_id'],
            'question': task.get('question', ''), 'reviewer': author(project,review),
            'status': status, 'basis': '复核评价' if revised else '原始评价',
            'harm':review.get('harm'),'case_raw':review.get('ratings',{}).get('case_rubric',{}).get('raw'),
            'flag': pending(task),'flag_reason':review.get('flag_reason'),'seconds':review.get('seconds'),
            'included': status == 'completed' or (include_drafts and status == 'draft'),
            'notes': review.get('notes', ''),
            'ratings': {m['id']: {'value': review.get('ratings', {}).get(m['id'], {}).get('value'),
                                  'label': '— (skip)' if review.get('ratings',{}).get(m['id'],{}).get('exempt') else rating_label(m, review.get('ratings', {}).get(m['id'], {}).get('value')),
                                  'reason': review.get('ratings', {}).get(m['id'], {}).get('reason', '')} for m in metrics},
        })
    selected = [r for r in rows if r['included']]
    stats = []
    for metric in metrics:
        numeric = metric['scheme']['kind'] in ('level', 'numeric')
        values = [r['ratings'][metric['id']]['value'] for r in selected]
        valid = [v for v in values if not missing(v) and v not in ('na', 'unknown')]
        numbers = []
        if numeric:
            for v in valid:
                try:
                    number = float(v)
                    if math.isfinite(number): numbers.append(number)
                except (TypeError, ValueError): pass
        counts = Counter()
        for v in valid:
            for choice in (v if isinstance(v, list) else [v]):
                counts[rating_label(metric, choice)] += 1
        stats.append({'id': metric['id'], 'name': metric['name'], 'numeric': numeric,
                      'eligible': len(values), 'valid': len(valid), 'n': len(numbers) if numeric else len(valid),
                      'missing': sum(missing(v) for v in values), 'na': values.count('na'), 'unknown': values.count('unknown'),
                      'mean': mean(numbers) if numbers else None, 'median': median(numbers) if numbers else None,
                      'variance': variance(numbers) if len(numbers) > 1 else None,
                      'stddev': stdev(numbers) if len(numbers) > 1 else None,
                      'min': min(numbers) if numbers else None, 'max': max(numbers) if numbers else None,
                      'distribution': [{'label': label, 'count': count, 'proportion': count / len(valid)} for label, count in counts.items()]})
    return {'project_id': project['id'], 'project_name': project['name'],
            'generated_at': datetime.now(timezone.utc).isoformat(), 'basis': basis, 'include_drafts': include_drafts,
            'total': len(rows), 'completed': sum(r['status'] == 'completed' for r in rows), 'included': len(selected),
            'metrics': [{'id': m['id'], 'name': m['name'], 'numeric': m['scheme']['kind'] in ('level', 'numeric')} for m in metrics], 'rows': rows, 'statistics': stats}


def checklist_sheets(snapshot):
    statuses = {'completed': '已提交', 'draft': '草稿', 'unreviewed': '未评审'}
    rows = []
    for r in snapshot['rows']:
        row = {'样本编号': r['sample_id'], '回答编号': r['response_id'], '评审者': r['reviewer'],
               '状态': statuses.get(r['status'], r['status']), '评价来源': r['basis'],
               '纳入统计': '是' if r['included'] else '否', '待复核': '是' if r['flag'] else '否', '医学问题': r['question']}
        for i, m in enumerate(snapshot['metrics'], 1):
            rating = r['ratings'][m['id']]
            # Preserve numeric values (including zero) while keeping special states readable.
            value = rating['value']
            if m['numeric'] and not missing(value) and value not in ('na', 'unknown'):
                try:
                    converted = float(value)
                    if math.isfinite(converted): value = converted
                except (TypeError, ValueError): pass
            row[f'{i}. {m["name"]}'] = None if missing(value) else rating['label'] if isinstance(value, list) or value in ('na', 'unknown') else value
            row[f'{i}. {m["name"]} · 理由'] = rating['reason']
        row['安全性']=r['harm']
        row['核查原始分']=r['case_raw']
        row['备注'] = r['notes']
        row['用时（秒）'] = r['seconds']
        row['待复核原因'] = r['flag_reason']
        rows.append(row)
    stat_rows = [{'指标': s['name'], '类型': '数值' if s['numeric'] else '分类', '纳入任务数': s['eligible'],
                  '有效评分数': s['valid'], '数值样本数': s['n'] if s['numeric'] else None,
                  '未评分': s['missing'], '不适用': s['na'], '无法判断': s['unknown'],
                  '平均数': s['mean'], '中位数': s['median'], '样本方差': s['variance'], '样本标准差': s['stddev'],
                  '最小值': s['min'], '最大值': s['max'],
                  '选项分布': '；'.join(f'{d["label"]}：{d["count"]}（{d["proportion"]:.1%}）' for d in s['distribution'])} for s in snapshot['statistics']]
    notes = [{'项目': '项目名称', '说明': snapshot['project_name']},
             {'项目': '快照时间（UTC）', '说明': snapshot['generated_at']},
             {'项目': '评价来源', '说明': '最新人工评价（复核优先，每任务仅一次）' if snapshot['basis'] == 'latest' else '原始人工评价'},
             {'项目': '统计范围', '说明': '已提交及草稿评价' if snapshot['include_drafts'] else '仅已提交评价'},
             {'项目': '缺失值', '说明': '未评分、不适用、无法判断不参与均值、方差或选项占比；零分正常参与。'},
             {'项目': '方差与标准差', '说明': '样本口径，分母 n−1；有效数值少于 2 个时留空。'},
             {'项目': '分类指标', '说明': '不计算均值与方差；选项占比以该指标有效评分任务数为分母，多选合计可超过100%。'},
             {'项目': '数据说明', '说明': '仅人工评价，不包含 AI 评分；本文件为导出时快照，不会自动连接软件更新。'}]
    return {'评审清单': rows, '指标统计': stat_rows, '统计口径': notes}
