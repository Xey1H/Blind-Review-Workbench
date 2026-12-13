"""Built-in practice project. The marker and all rows commit together."""
import json
import secrets

from .bookmarks import BOOKMARKS_VERSION, default_bookmarks
from .presets import metrics_for
from .storage import ROOT, conn, dump, now, uid, validate_ratings

MARKER = 'starter_project'


def create_starter(*, automatic=False):
    with conn() as db:
        db.execute('BEGIN IMMEDIATE')
        if automatic and db.execute('SELECT 1 FROM settings WHERE id=?', (MARKER,)).fetchone():
            return
        cases = json.loads((ROOT / 'examples' / 'starter.json').read_text(encoding='utf-8'))
        at = now()
        metrics = [m for m in metrics_for('evidence') if m['id'] in ('faithfulness', 'hallucination', 'uncertainty')]
        project = dict(id=uid(), name='从摘要到结论 · 证据盲评', demo='starter',
                       description='3 道虚构题 · 2 个模型 · 4 条示范',
                       reviewer_id='R001', reviewer_key=uid(), created_at=at, updated_at=at,
                       metrics=metrics, version=1, template='evidence', mode='strict',
                       locked=True, config_confirmed=True, attachments=[],
                       bookmarks=default_bookmarks(), bookmarks_version=BOOKMARKS_VERSION)
        example_reviewer = uid()
        rows = []
        for i, case in enumerate(cases, 1):
            answers = case.pop('answers')
            secrets.SystemRandom().shuffle(answers)
            for j, answer in enumerate(answers, 1):
                response = answer['response']
                model = answer['model']
                row = dict(case, id=uid(), sample_id=f'DEMO-{i:03}', response_id=f'R{j:02}',
                           specialty='研究方法与证据评价', response=response,
                           instructions='仅依据虚构摘要评分。先核对结论，再检查是否编造了数据或忽略了证据局限。',
                           raw=dict(case, response=response, model=model), source_answer=model,
                           multi_answer=True, revisions=[], ai_records=[], review={})
                if 'ratings' in answer:
                    ratings = {k: dict(value=v, reason=r) for k, (v, r) in answer['ratings'].items()}
                    validate_ratings(project, ratings, require=True)
                    marks = []
                    if 'mark' in answer:
                        text, category, reason = answer['mark']
                        start = response.index(text)
                        marks.append(dict(id=uid(), text=text, start=start, end=start+len(text),
                                          offset_basis='rendered_text_content', answer='A', type=category,
                                          severity='一般', reason=reason, evidence=case['evidence']))
                    row['review'] = dict(status='completed', ratings=ratings, annotations=marks,
                                         flag=False, flag_reason='', notes='示范评分', seconds=None,
                                         updated_at=at, rubric_version=1, reviewer_id='示例评审者',
                                         reviewer_key=example_reviewer)
                rows.append(row)
        project['position'] = next(i for i, row in enumerate(rows) if not row['review'])
        pid = project['id']
        db.execute('INSERT INTO projects VALUES(?,?)', (pid, dump(project)))
        db.executemany('INSERT INTO tasks VALUES(?,?,?)', [(t['id'], pid, dump(t)) for t in rows])
        db.execute('INSERT INTO audit(project_id,at,action,body) VALUES(?,?,?,?)',
                   (pid, at, 'create_starter', dump(dict(automatic=automatic, count=len(rows)))))
        db.execute('INSERT OR IGNORE INTO settings VALUES(?,?)', (MARKER, dump(pid)))
    return project
