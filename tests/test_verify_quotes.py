"""Offline tests for scripts/verify_quotes.py: nothing here touches the network."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location("verify_quotes", ROOT / "scripts" / "verify_quotes.py")
vq = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(vq)


class NormaliseTests(unittest.TestCase):
    def test_folds_typographic_quotes_dashes_and_spaces(self):
        self.assertEqual(vq.normalise("It’s  a long–tail"), "it's a long-tail")


class PageTextTests(unittest.TestCase):
    def test_inline_tags_do_not_split_words(self):
        self.assertIn("precise looking numbers", vq.page_text("<p>pre<em>cise</em> looking numbers</p>"))

    def test_block_tags_separate_words(self):
        self.assertIn("first second", vq.page_text("<p>first</p><p>second</p>"))

    def test_scripts_are_ignored(self):
        self.assertNotIn("tracker", vq.page_text("<p>text</p><script>tracker()</script>"))


class QuotationTests(unittest.TestCase):
    def test_link_after_the_quotation_wins(self):
        md = 'He says "one two three four five" ([21 November][p21]) and more ([28 November][p28]).'
        self.assertEqual(vq.quotations(md), [("one two three four five", "p21")])

    def test_table_row_uses_the_link_before_the_quotation(self):
        md = ("| Date | Post | Note |\n|---|---|---|\n"
              '| 17 Nov | [A post][p17] | "one two three four five" |\n'
              "| 21 Nov | [Another][p21] | nothing quoted |\n")
        self.assertEqual(vq.quotations(md), [("one two three four five", "p17")])

    def test_full_url_link_is_attributed(self):
        url = vq.POSTS["p28"]
        md = f'Quoted "one two three four five" ([28 November]({url}#section)).'
        self.assertEqual(vq.quotations(md), [("one two three four five", "p28")])

    def test_curly_quotations_are_checked_too(self):
        md = "He says “one two three four five” ([17 November][p17])."
        self.assertEqual(vq.quotations(md), [("one two three four five", "p17")])

    def test_short_quotes_and_code_blocks_are_skipped(self):
        md = 'A "short one" here.\n\n```text\n"one two three four five six"\n```\n'
        self.assertEqual(vq.quotations(md), [])

    def test_quotation_without_a_link_has_no_source(self):
        self.assertEqual(vq.quotations('"one two three four five" alone.'), [("one two three four five", None)])


class VerdictTests(unittest.TestCase):
    POSTS = {"p17": "alpha beta gamma delta epsilon", "p21": "", "p28": "one two three four five"}

    def test_found_in_its_own_post(self):
        self.assertEqual(vq.verdict("Alpha beta gamma delta epsilon", "p17", self.POSTS), "OK")

    def test_found_only_in_another_post_is_missing(self):
        self.assertEqual(vq.verdict("one two three four five", "p17", self.POSTS), "MISSING")

    def test_no_link_is_not_verified(self):
        self.assertEqual(vq.verdict("one two three four five", None, self.POSTS), "NO LINK")


if __name__ == "__main__":
    unittest.main()
