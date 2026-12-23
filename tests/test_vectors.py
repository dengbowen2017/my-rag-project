import unittest

from my_rag_project.chunking import Chunk
from my_rag_project.retrieval import cosine_search


class CosineTests(unittest.TestCase):
    def test_normalizes_and_preserves_ties_and_sources(self):
        chunks = [Chunk("a", n, 1, "text") for n in range(1, 5)]
        matrix = [[10, 10], [1, 0], [2, 0], [-1, 0]]
        hits = cosine_search(chunks, matrix, [3, 0])
        self.assertEqual([c.page for _, c in hits], [2, 3, 1, 4])
        self.assertAlmostEqual(hits[2][0], 2 ** -0.5)
        self.assertEqual(cosine_search(chunks, matrix, [3, 0], 2), hits[:2])

    def test_rejects_invalid_vectors(self):
        for row, query in [([0], [1]), ([1], [0]), ([1], [1, 2]),
                           ([float("nan")], [1]), ([1], [float("inf")])]:
            with self.subTest(row=row, query=query), self.assertRaises(ValueError):
                cosine_search([Chunk("x", 1, 1, "test")], [row], query)
