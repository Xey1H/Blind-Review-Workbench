import unittest
from backend.advanced import describe,paired,alpha,friedman,wilcoxon,holm

class Statistics(unittest.TestCase):
    def test_ranks(self):
        self.assertEqual(wilcoxon([0,1,1,2])['test_p'],.25)
        self.assertEqual(wilcoxon([0,0])['test_p'],1)
        self.assertEqual(paired([4,5],[1,2],'level')['cliff_delta'],1)
        self.assertAlmostEqual(paired([2,3,4],[1,1,1],'numeric')['cohen_dz'],2)
        self.assertEqual(paired([1]*6,[0]*6,'binary')['test_p'],.03125)
        self.assertAlmostEqual(friedman([[1,2,3]]*3)['p'],.049787068367863944)
        self.assertEqual(friedman([[1,1,3]]*3)['statistic'],6)
        self.assertEqual(describe([1,2,3,4])['iqr'],1.5)
        rows=[{'test_p':.02},{'test_p':.01},{'test_p':.5}];holm(rows)
        self.assertEqual([row['test_holm'] for row in rows],[.04,.03,.5])

    def test_incomplete(self):
        units=[[0,None,0],[1,1,None],[0,1],[None,1]]
        self.assertAlmostEqual(alpha(units),4/9)
        self.assertAlmostEqual(alpha(units,'ordinal'),4/9)
        self.assertAlmostEqual(alpha(units,'interval'),4/9)
        self.assertIsNone(alpha([[0,None],[1,None]]))

    def test_figures_and_judge(self):
        from xml.etree.ElementTree import fromstring
        from backend.figures import figures,TITLES
        from backend.reproduce import analyze
        metric=dict(id='score',name='A&B',scheme=dict(kind='level',options=[dict(value=str(value)) for value in (1,2,3)]))
        preference=dict(id='choice',name='Preference',scheme=dict(kind='ab'))
        meta=dict(metrics=[metric,preference])
        records=[dict(task=index,sample=index//2,specialty='unit',model=model,other='',ratings={'score':str(score)},risk='severe',ai={'score':str(score)},length=score*10)
                 for index,(model,score) in enumerate([('A',1),('B',3),('A',2),('B',2)])]
        records.append(dict(task=4,sample=3,specialty='unit',model='A',other='B',ratings={'choice':'A'},risk=None,ai={},length=20))
        result=analyze(meta,records,[],[])
        self.assertEqual(result['judge'][0]['quadratic'],1)
        self.assertAlmostEqual(result['judge'][0]['human_length'],1)
        self.assertEqual(result['subgroup_pairs'][0]['n'],2)
        for english in (True,False):
            charts=figures(result,english)
            self.assertEqual(set(charts),set(TITLES))
            for chart in charts.values():self.assertEqual(fromstring(chart).tag,'{http://www.w3.org/2000/svg}svg')
