"""Build a tiny Hugo site with the real templates and synthetic references."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def item(title, doi="", kind="article-journal", author="Smith", **extra):
    return {"type": kind, "title": title, "DOI": doi, "author": [{"family": author}],
            "issued": {"date-parts": [[2025]]}, **extra}


class PublicationTests(unittest.TestCase):
    def render(self, records, selected_dois=None):
        with tempfile.TemporaryDirectory() as folder:
            site = Path(folder)
            for path in ("layouts/partials/publication-items.html",
                         "layouts/partials/publication-title.html",
                         "layouts/partials/research-publications.html", "layouts/research/single.html",
                         "layouts/partials/pubs-zotero.html", "layouts/publications/list.html",
                         "content/publications/_index.md"):
                (site / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / path, site / path)
            (site / "data").mkdir()
            (site / "data/publications.zotero.json").write_text(json.dumps(records))
            (site / "data/preprint_versions.yaml").write_text('"10.1234/pre": "10.1234/final"\n')
            (site / "hugo.toml").write_text('baseURL = "https://example.org/"')
            (site / "layouts/_default").mkdir()
            (site / "layouts/_default/baseof.html").write_text('{{ block "main" . }}{{ end }}')
            (site / "layouts/index.html").write_text('{{ partial "pubs-zotero.html" . }}')
            if selected_dois is not None:
                topic = site / "content/research/topic.md"
                topic.parent.mkdir()
                topic.write_text(json.dumps({"title": "Topic", "selected_dois": selected_dois}))
            subprocess.run(["hugo", "--quiet"], cwd=site, check=True)
            if selected_dois is not None:
                return (site / "public/research/topic/index.html").read_text()
            return [(site / name).read_text() for name in
                    ("public/index.html", "public/publications/index.html")]

    def test_research_selections_follow_the_editor_order(self):
        records = [
            item("Second selection", "10.1234/conf", "paper-conference"),
            item("FIRST SELECTION", "10.1234/pre", "preprint", publisher="bioRxiv"),
            item("Other topic", "10.1234/other"),
        ]
        page = self.render(records, ["https://doi.org/10.1234/PRE", "10.1234/conf",
                                     "doi: 10.1234/pre", "10.1234/missing"])
        self.assertLess(page.index("First selection"), page.index("Second selection"))
        self.assertEqual(page.count('href="https://doi.org/10.1234/pre"'), 1)
        self.assertIn("bioRxiv preprint", page)
        self.assertIn("Conference paper", page)
        self.assertNotIn("Other topic", page)
        self.assertNotIn("Selected publications", self.render(records, []))

    def test_sentence_case_only_for_all_caps_titles(self):
        records = [
            item("COMPUTATIONALLY GUIDED EARLY CELL FATE SPECIFICATION FOR LIVER ORGANOID DESIGN", "10.1234/test"),
            item("A STUDY OF GAUCHER DISEASE: <i>IN SILICO</i> ANALYSIS"),
            item("RNA AND DNA CIRCUITS FOR ETV2 AND CRISPR-CAS9"),
            item("From miRNA to iPSCs and DNA"),
        ]
        for page in self.render(records):
            self.assertIn("Computationally guided early cell fate specification for liver organoid design", page)
            self.assertIn("A study of Gaucher disease: in silico analysis", page)
            self.assertIn("RNA and DNA circuits for ETV2 and CRISPR-Cas9", page)
            self.assertIn("From miRNA to iPSCs and DNA", page)

    def test_eligibility_and_doi_normalization(self):
        records = [
            item("A study", "10.1234/Ex"),
            item("A study", " https://dx.doi.org/10.1234/ex "),
            item("A study", "doi: 10.1234/EX"),
            item("A study", URL="https://doi.org/10.1234/ex"),
            item("Proceedings", kind="paper-conference"),
            item("Without DOI", issued={}),
            item("Grant record", **{"container-title": "NSF Award"}),
            item("Not a paper", kind="patent"),
        ]
        for page in self.render(records):
            self.assertEqual(page.count('class="pub-title"'), 3)
            self.assertEqual(page.count("A study"), 1)
            self.assertIn("Conference paper", page)
            self.assertIn("Without DOI", page)
            self.assertIn("No year", page)
            self.assertNotIn("Grant record", page)
            self.assertNotIn("Not a paper", page)

    def test_keep_both_versions_and_link_only_clear_matches(self):
        records = [
            item("Early title", "10.1234/pre", "preprint"),
            item("Revised title", "10.1234/final"),
            item("Same title!", "10.48550/arXiv.1234.56789", "article"),
            item("Same title", kind="paper-conference", URL="https://example.org/paper"),
            item("Same title", "10.1234/unrelated", "preprint", author="Jones"),
            item("Ambiguous", kind="preprint"),
            item("Ambiguous", "10.1234/a"),
            item("Ambiguous", "10.1234/b"),
        ]
        for order in (records, records[::-1]):
            for page in self.render(order):
                self.assertEqual(page.count('class="pub-title"'), len(records))
                self.assertEqual(page.count("Preprint"), 4)
                self.assertEqual(page.count("Published version"), 2)
                self.assertEqual(page.count('href="https://doi.org/10.1234/final"'), 2)
                self.assertEqual(page.count('href="https://example.org/paper"'), 2)
