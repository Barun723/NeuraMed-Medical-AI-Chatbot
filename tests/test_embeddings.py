import os
import tempfile
import unittest
from unittest.mock import patch

from app.components import embeddings


class EmbeddingTests(unittest.TestCase):
    def setUp(self):
        self.original_model = embeddings._embedding_model
        embeddings._embedding_model = None

    def tearDown(self):
        embeddings._embedding_model = self.original_model

    @patch.dict(os.environ, {}, clear=True)
    @patch.object(embeddings, "FastEmbedEmbeddings")
    def test_model_uses_temp_cache_without_vercel_environment_flag(self, model_factory):
        model_factory.return_value = object()

        embeddings.get_embedding_model()

        self.assertEqual(
            model_factory.call_args.kwargs["cache_dir"],
            os.path.join(tempfile.gettempdir(), "fastembed"),
        )


if __name__ == "__main__":
    unittest.main()