import unittest

from my_rag_project.chunking import split_pages
from my_rag_project.documents import Page


class ChunkTests(unittest.TestCase):
    def test_overlap_stays_in_paragraph_and_page(self):
        pages = [Page("x", 1, "one two three\n\nfour"), Page("x", 2, "five")]
        chunks = split_pages(pages, 9, 3)
        self.assertEqual([c.text for c in chunks], ["one two", "two three", "four", "five"])
        self.assertEqual([c.index for c in chunks], [1, 2, 3, 1])
        ids = [c.chunk_id for c in chunks]
        self.assertEqual(len(set(ids)), 4)
        self.assertEqual(ids, [c.chunk_id for c in split_pages(pages, 9, 3)])
        self.assertNotEqual(ids[0], split_pages(pages, 9)[0].chunk_id)

    def test_large_overlap_and_long_words_make_progress(self):
        pages = [Page("x", 1, "a b c abcdefg")]
        self.assertEqual([c.text for c in split_pages(pages, 3, 2)],
                         ["a b", "b c", "abc", "def", "g"])
        with self.assertRaises(ValueError):
            split_pages(pages, 3, 3)
