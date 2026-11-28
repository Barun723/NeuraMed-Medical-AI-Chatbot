import os
import unittest
from unittest.mock import patch

from app.components import llm


class LLMTests(unittest.TestCase):
    def setUp(self):
        self.original_state = (
            llm._llm_instance,
            llm._cached_model_name,
            llm._cached_key_fingerprint,
        )
        llm._llm_instance = None
        llm._cached_model_name = None
        llm._cached_key_fingerprint = None

    def tearDown(self):
        (
            llm._llm_instance,
            llm._cached_model_name,
            llm._cached_key_fingerprint,
        ) = self.original_state

    def test_runtime_key_precedes_imported_key(self):
        with (
            patch.object(llm, "GROQ_API_KEY", "stale-import-key"),
            patch.dict(os.environ, {"GROQ_API_KEY": "runtime-key"}),
            patch.object(llm, "ChatGroq") as client_factory,
        ):
            llm.load_llm()

        self.assertEqual(client_factory.call_args.kwargs["groq_api_key"], "runtime-key")
        self.assertEqual(
            client_factory.call_args.kwargs["model_kwargs"],
            {"max_completion_tokens": 512},
        )

    def test_runtime_key_change_rebuilds_cached_client(self):
        with patch.dict(os.environ, {"GROQ_API_KEY": "first-runtime-key"}), patch.object(
            llm, "ChatGroq"
        ) as client_factory:
            client_factory.side_effect = [object(), object()]
            first_client = llm.load_llm()
            with patch.dict(os.environ, {"GROQ_API_KEY": "second-runtime-key"}):
                second_client = llm.load_llm()

        self.assertEqual(client_factory.call_count, 2)
        self.assertIsNot(first_client, second_client)


if __name__ == "__main__":
    unittest.main()
