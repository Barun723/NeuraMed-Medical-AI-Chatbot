import os
from pathlib import Path
import unittest
from unittest.mock import patch

from app.components import embeddings
from app.config.config import BASE_DIR


class EmbeddingTests(unittest.TestCase):
    def setUp(self):
        self.original_model = embeddings._embedding_model
        embeddings._embedding_model = None

    def tearDown(self):
        embeddings._embedding_model = self.original_model

    @patch.dict(os.environ, {}, clear=True)
    @patch.object(embeddings, "FastEmbedEmbeddings")
    def test_model_uses_bundled_offline_cache(self, model_factory):
        model_factory.return_value = object()

        embeddings.get_embedding_model()

        self.assertEqual(
            model_factory.call_args.kwargs["cache_dir"],
            os.path.join(BASE_DIR, "vectorstore", "fastembed"),
        )
        self.assertEqual(os.environ["HF_HUB_OFFLINE"], "1")
        self.assertTrue(Path(model_factory.call_args.kwargs["cache_dir"]).is_dir())


if __name__ == "__main__":
    unittest.main()