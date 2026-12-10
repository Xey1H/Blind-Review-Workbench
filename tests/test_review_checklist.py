import unittest
from backend.review_checklist import build_checklist, checklist_sheets


class ChecklistStatistics(unittest.TestCase):
    def setUp(self):
        self.project = {'id': 'p', 'name': '统计测试', 'reviewer_id': 'R1', 'metrics': [
            {'id': 'score', 'name': '评分', 'scheme': {'kind': 'numeric'}},
            {'id': 'risk', 'name': '风险', 'scheme': {'kind': 'binary', 'options': [{'value': 'yes', 'label': '是'}, {'value': 'no', 'label': '否'}]}}
        ]}
        self.tasks = []
        for i, (value, risk, status) in enumerate([(0, 'yes', 'completed'), ('4', 'no', 'completed'), ('na', 'unknown', 'completed'), (None, None, 'completed'), ('unknown', 'na', 'completed'), (10, 'yes', 'draft')]):
            self.tasks.append({'id': str(i), 'sample_id': str(i), 'response_id': 'R01', 'question': '=danger',
                               'raw': {'model': 'SECRET'}, 'ai_records': [{'ratings': {'score': 100}}],
                               'review': {'status': status, 'ratings': {'score': {'value': value}, 'risk': {'value': risk}}}})

    def test_numeric_zero_missing_and_categories(self):
        result = build_checklist(self.project, self.tasks)
        score, risk = result['statistics']
        self.assertEqual((result['total'], result['included']), (6, 5))
        self.assertEqual((score['n'], score['mean'], score['median'], score['variance']), (2, 2, 2, 8))
        self.assertEqual((score['min'], score['max'], score['missing'], score['na'], score['unknown']), (0, 4, 1, 1, 1))
        self.assertIsNone(risk['mean'])
        self.assertEqual(risk['distribution'], [{'label': '是', 'count': 1, 'proportion': .5}, {'label': '否', 'count': 1, 'proportion': .5}])
        self.assertNotIn('SECRET', str(result))
        sheets = checklist_sheets(result)
        self.assertIsInstance(sheets['评审清单'][1]['1. 评分'], float)
        self.assertEqual(sheets['评审清单'][0]['1. 评分'], 0)
        self.assertEqual(sheets['指标统计'][0]['样本方差'], 8)

    def test_revised_once_and_drafts_opt_in(self):
        self.tasks[0]['revised_review'] = {'status': 'completed', 'ratings': {'score': {'value': 2}, 'risk': {'value': 'no'}}}
        latest = build_checklist(self.project, self.tasks)
        self.assertEqual(latest['statistics'][0]['mean'], 3)
        self.assertEqual(latest['statistics'][0]['n'], 2)
        self.assertEqual(latest['rows'][0]['basis'], '复核评价')
        original = build_checklist(self.project, self.tasks, 'original')
        self.assertEqual(original['statistics'][0]['mean'], 2)
        with_drafts = build_checklist(self.project, self.tasks, include_drafts=True)
        self.assertEqual(with_drafts['statistics'][0]['n'], 3)
        self.assertEqual(with_drafts['included'], 6)

    def test_empty_and_singleton(self):
        empty = build_checklist(self.project, [])
        self.assertEqual(empty['total'], 0)
        self.assertIsNone(empty['statistics'][0]['mean'])
        single = build_checklist(self.project, self.tasks[:1])['statistics'][0]
        self.assertEqual(single['mean'], 0)
        self.assertIsNone(single['variance'])
        self.assertIsNone(single['stddev'])

    def test_numeric_category_codes_are_not_scores(self):
        self.project['metrics'][0]['scheme']['kind'] = 'category'
        self.assertIsNone(build_checklist(self.project, self.tasks)['statistics'][0]['mean'])
        self.project['metrics'][0]['scheme']['kind'] = 'multi'
        self.tasks[0]['review']['ratings']['score']['value'] = ['a', 'b']
        s = build_checklist(self.project, self.tasks[:1])['statistics'][0]
        self.assertEqual(s['valid'], 1)
        self.assertEqual([d['proportion'] for d in s['distribution']], [1, 1])
