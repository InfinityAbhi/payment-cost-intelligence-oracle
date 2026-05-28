from __future__ import annotations

import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
GENERATOR = PROJECT_ROOT / "scripts" / "generate_dummy_data.py"


def csv_count(path: Path) -> int:
    with path.open(newline="", encoding="utf-8") as handle:
        return max(sum(1 for _ in handle) - 1, 0)


class GeneratorSmokeTest(unittest.TestCase):
    def test_generator_creates_required_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir)
            subprocess.run(
                [
                    sys.executable,
                    str(GENERATOR),
                    "--transactions",
                    "250",
                    "--clients",
                    "3",
                    "--locations-per-client",
                    "2",
                    "--output-dir",
                    str(output),
                ],
                check=True,
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
            )

            expected = [
                "clients.csv",
                "merchant_locations.csv",
                "card_networks.csv",
                "card_types.csv",
                "fee_tiers.csv",
                "payment_transactions.csv",
                "fee_details.csv",
                "chargebacks.csv",
                "dataset_manifest.json",
            ]
            for name in expected:
                self.assertTrue((output / name).exists(), name)

            self.assertEqual(csv_count(output / "payment_transactions.csv"), 250)
            self.assertEqual(csv_count(output / "clients.csv"), 3)
            self.assertEqual(csv_count(output / "merchant_locations.csv"), 6)

            with (output / "payment_transactions.csv").open(newline="", encoding="utf-8") as handle:
                row = next(csv.DictReader(handle))
            self.assertTrue(row["client_id"])
            self.assertTrue(row["location_id"])
            self.assertTrue(row["transaction_amount"])


if __name__ == "__main__":
    unittest.main()
