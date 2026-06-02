import csv
import tempfile
import unittest
from pathlib import Path

from pubmed_lit_finder.exporter import export_csv
from pubmed_lit_finder.models import Article


class ExporterTestCase(unittest.TestCase):
    def test_export_csv_utf8_sig(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "结果.csv"
            export_csv(
                output,
                [
                    Article(
                        pmid="123",
                        title="中文标题",
                        authors=["Li M", "Wang X"],
                        journal="Test Journal",
                        publication_year="2025",
                        doi="10.1000/test",
                        abstract="摘要",
                        query="检索式",
                    )
                ],
            )

            with output.open("r", encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))

        self.assertEqual(rows[0]["Title"], "中文标题")
        self.assertEqual(rows[0]["Authors"], "Li M; Wang X")
        self.assertEqual(rows[0]["PubMed Link"], "https://pubmed.ncbi.nlm.nih.gov/123/")


if __name__ == "__main__":
    unittest.main()
