import unittest
from official_batch.eight_report import aggregate

CANDIDATES = [dict(key=f'q{q}_{i}',question=q,label=f'{q}/{i}') for q in (3,4) for i in range(4)]


class OfficialStatisticsTests(unittest.TestCase):
    def test_failures_are_retained_but_not_zero_seconds(self):
        rows = [dict(key='q3_0',official_total=10,passed=True,average_time_s=272,virtual_time_s=2720),
                dict(key='q3_0',official_total=10,passed=False,average_time_s=None),
                dict(key='q3_0',passed=False)]
        groups,overall=aggregate(rows,CANDIDATES)
        self.assertEqual(groups[0]['mean'],272)
        self.assertEqual(groups[0]['attempts'],2)
        self.assertEqual(overall[0]['attempts'],3)
        self.assertAlmostEqual(overall[0]['pass_rate'],1/3)

    def test_shared_strata_prevent_count_mixture_bias(self):
        rows=[]
        for i in range(4):
            for count,value,n in [(10,200+i,1),(16,400+i,10 if i==0 else 1)]:
                rows += [dict(key=f'q3_{i}',official_total=count,passed=True,average_time_s=value,virtual_time_s=value*count)]*n
        rows.append(dict(key='q3_0',official_total=13,passed=True,average_time_s=900,virtual_time_s=11700))
        groups,overall=aggregate(rows,CANDIDATES)
        self.assertEqual(overall[0]['common_counts'],[10,16])
        self.assertEqual(overall[0]['matched_mean'],300)
        self.assertEqual(overall[3]['matched_mean'],303)
        self.assertIsNone(overall[4]['matched_mean'])

    def test_single_sample_has_no_estimated_deviation(self):
        groups,_=aggregate([dict(key='q3_0',official_total=10,passed=True,average_time_s=280,virtual_time_s=2800)],CANDIDATES)
        self.assertIsNone(groups[0]['stdev'])
        self.assertEqual(groups[0]['times'],[280])

    def test_new_candidate_preserves_old_samples_and_separates_version(self):
        candidates=CANDIDATES+[dict(key='q3_bounded_hash',question=3,label='新 bounded')]
        rows=[dict(key='q3_0',official_total=10,passed=True,average_time_s=280,virtual_time_s=2800),
              dict(key='q3_bounded_hash',official_total=10,passed=True,average_time_s=260,virtual_time_s=2600)]
        groups,overall=aggregate(rows,candidates)
        self.assertEqual(sum(g['attempts'] for g in overall),2)
        self.assertEqual(overall[0]['mean'],280)
        self.assertEqual(overall[-1]['mean'],260)


if __name__=='__main__':
    unittest.main()
