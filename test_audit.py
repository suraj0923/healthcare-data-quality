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
