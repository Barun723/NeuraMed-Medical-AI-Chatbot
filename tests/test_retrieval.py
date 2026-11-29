import unittest

from app.components.vector_store import load_vector_store


class QuickPromptRetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vector_store = load_vector_store()

    def test_quick_prompts_retrieve_matching_medical_evidence(self):
        cases = {
            "What are common cold symptoms?": ("runny nose", "sneezing", "sore throat"),
            "How can I lower high blood pressure?": ("hypertension", "sodium", "lifestyle"),
            "How is diabetes managed?": ("blood glucose", "insulin", "treatment"),
            "What causes chronic headaches?": ("headache", "cluster", "migraine"),
        }

        for query, expected_terms in cases.items():
            with self.subTest(query=query):
                documents = self.vector_store.similarity_search(query, k=5)
                retrieved_text = " ".join(document.page_content.lower() for document in documents)
                self.assertTrue(
                    any(term in retrieved_text for term in expected_terms),
                    f"No expected medical evidence retrieved for {query!r}",
                )


if __name__ == "__main__":
    unittest.main()