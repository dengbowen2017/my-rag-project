import unittest
from unittest.mock import Mock, patch

from my_rag_project.embeddings import Encoder, EncoderError, QUERY_PREFIX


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
        with self.assertRaisesRegex(EncoderError, "513") as query:
            encoder.query("long")
        self.assertTrue(query.exception.query_too_long)
        with self.assertRaises(EncoderError) as document:
            encoder.documents(["long"])
        self.assertFalse(document.exception.query_too_long)
        self.assertEqual(encoder.model.embed.call_count, 2)

    @patch("fastembed.TextEmbedding")
    def test_encoder_failures_preserve_the_sdk_cause(self, factory):
        failure = RuntimeError("backend unavailable")
        factory.side_effect = failure
        with self.assertRaises(EncoderError) as load:
            Encoder()
        self.assertIs(load.exception.__cause__, failure)

        factory.side_effect = None
        encoder = Encoder()
        encoder.model.embed.side_effect = failure
        with self.assertRaises(EncoderError) as inference:
            encoder.query("why")
        self.assertIs(inference.exception.__cause__, failure)
