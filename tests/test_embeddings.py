import unittest
from unittest.mock import Mock, patch

from my_rag_project.embeddings import Encoder, QUERY_PREFIX


class EncodingTests(unittest.TestCase):
    @patch("fastembed.TextEmbedding")
    def test_query_prefix_and_overflow(self, factory):
        encoder = Encoder()
        encoder.tokenizer = Mock()
        encoder.tokenizer.encode.return_value.ids = range(512)
        encoder.model.embed.return_value = [[1, 2]]
        encoder.documents(["paper"])
        self.assertEqual(encoder.model.embed.call_args.args[0], ["paper"])
        encoder.query("why")
        self.assertEqual(encoder.model.embed.call_args.args[0], [QUERY_PREFIX + "why"])
        encoder.tokenizer.encode.return_value.ids = range(513)
        with self.assertRaisesRegex(ValueError, "513"):
            encoder.query("long")
        self.assertEqual(encoder.model.embed.call_count, 2)
