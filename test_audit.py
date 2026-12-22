import unittest
from io import StringIO
from audit import audit

HEADER = "encounter_id,patient_nbr,time_in_hospital,readmitted,weight\n"


class AuditTests(unittest.TestCase):
    def test_multiple_errors_one_failure(self):
        r = audit(StringIO(HEADER + "1,A,1,NO,?\n1,?,15,X,?\n"))
        self.assertEqual((r["failed_rows"], len(r["errors"])), (1, 4))
        self.assertEqual(r["missing_counts"]["weight"], 2)

    def test_repeat_patient_is_valid(self):
        r = audit(StringIO(HEADER + "1,A,14,>30,?\n2,A,1,<30,?\n"))
        self.assertEqual(r["passing_rows"], 2)

    def test_bad_file(self):
        for data in (HEADER, "a,b\n", HEADER+"1,A\n"):
            with self.assertRaises(ValueError):
                audit(StringIO(data))

    def test_normalized_change(self):
        from trends import compare
        def sample(n, count):
            return dict(rows=n, failed_rows=0, missing_counts={"weight":count})
        self.assertEqual(compare(sample(100,10),sample(200,30))["review"], ["weight"])
        self.assertEqual(compare(sample(100,10),sample(200,20))["review"], [])

    def test_removed_column_is_not_improvement(self):
        from trends import compare
        r = audit(StringIO(HEADER+"1,A,1,NO,?\n"))
        with self.assertRaises(ValueError):
            compare(r, dict(r, schema=r["schema"][:-1]))

    def test_malformed_quoting(self):
        import csv
        with self.assertRaises(csv.Error):
            audit(StringIO(HEADER+'1,A,1,NO,"bad\n'))


class RuleTests(unittest.TestCase):
    head = ("encounter_id,patient_nbr,time_in_hospital,readmitted,A1Cresult,"
            "discharge_disposition_id,constant\n")

    def run_audit(self, *rows):
        return audit(StringIO(self.head + "".join(r + "\n" for r in rows)))

    def test_coded_unknowns_are_counted_separately(self):
        r = self.run_audit("1,A,3,NO,None,18,x", "2,B,3,NO,>8,1,x")
        self.assertEqual(r["hidden_missing_counts"], {"A1Cresult": 1, "discharge_disposition_id": 1})
        self.assertEqual(r["missing_counts"], {})
        self.assertEqual(r["fields"]["A1Cresult"], dict(completeness=0.5, status="warn"))
        self.assertEqual((r["status"], r["constant_columns"]), ("warn", ["constant", "readmitted",
                                                                  "time_in_hospital"]))

    def test_readmission_after_death_fails(self):
        r = self.run_audit("1,A,3,<30,>8,11,x", "2,B,4,NO,>8,11,y")
        self.assertEqual((r["status"], r["errors"]), ("fail", {"readmission_after_death": 1}))

    def test_clean_batch_passes(self):
        r = self.run_audit("1,A,3,NO,>8,1,x", "2,B,4,<30,Norm,3,y")
        self.assertEqual(r["status"], "pass")

    def test_invalid_category_is_not_echoed(self):
        r = self.run_audit("1,A,3,NO,secret-123,1,x")
        self.assertEqual(r["errors"], {"invalid_A1Cresult": 1})
        self.assertNotIn("secret-123", str(r))

    def test_shift_new_category_and_volume(self):
        from trends import compare, needs_review
        def sample(rows, dist):
            return dict(rows=rows, failed_rows=0, missing_counts={}, distributions={"age": dist})
        same = compare(sample(10, {"a": 5, "b": 5}), sample(10, {"a": 5, "b": 5}))
        self.assertFalse(needs_review(same))
        moved = compare(sample(10, {"a": 9, "b": 1}), sample(30, {"a": 3, "b": 24, "c": 3}))
        self.assertEqual((list(moved["shifted"]), moved["new_categories"], moved["volume_review"]),
                         (["age"], {"age": ["c"]}, True))

    def test_dashboard_renders_aggregates_only(self):
        from audit import load_rules
        from report import page
        html = page(self.run_audit("9001,patient-77,3,NO,None,1,x"), load_rules())
        self.assertNotIn("patient-77", html)
        self.assertNotIn("__DATA__", html)
