"""Dependency-free checks run even in the lightweight discovery CI suite."""
import json,unittest
from pathlib import Path
from external_science_catalog import catalog,overview,detail
from external_science_checker import calibration,preflight

class ExternalScienceCatalogSmoke(unittest.TestCase):
    def test_pinned_catalog_and_known_result_controls(self):
        self.assertEqual(len(catalog()),6681)
        self.assertEqual(overview()["pilot_count"],2)
        self.assertEqual(sum(overview()["manifest"]["by_domain"].values()),6681)
        self.assertFalse(detail("CS-0001")["scientifically_verified"])
        receipts=calibration()
        for row in receipts.values():
            self.assertEqual(row["known_result"]["outcome"],"passed")
            self.assertEqual(row["invalid_control"]["outcome"],"failed")
    def test_payload_limits_are_fail_closed(self):
        with self.assertRaises(ValueError):preflight("css-code-v1",{"H_X":[[1]*73],"H_Z":[[1]*73]})
        with self.assertRaises(ValueError):preflight("matrix-rank-v1",{"m":1,"k":1,"n":1,"U":[[[1.0]]],"V":[[[1]]],"W":[[[1]]]})
