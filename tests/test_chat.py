import os
import secrets
import unittest
import warnings
from unittest.mock import patch

# Prevent tests from loading credentials or embedding models.
with patch('dotenv.load_dotenv'), patch.dict(os.environ, {'FLASK_SECRET_KEY': 'test-only-secret', 'GROQ_API_KEY': 'test-key'}):
    from app.application import app


class ChatTests(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        self.client = app.test_client()
        self.calls = []
        self.patcher = patch('app.application.create_qa_chain')
        self.factory = self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.factory.return_value.invoke.side_effect = self.answer

    def answer(self, payload):
        self.calls.append(payload)
        return {'result': 'An answer'}

    def post(self, text):
        return self.client.post('/', data={'prompt': text}, headers={'X-Requested-With': 'XMLHttpRequest'})

    def test_reload_preserves_history_and_clear_removes_it(self):
        self.post('What is diabetes?')
        self.client.get('/')
        with self.client.session_transaction() as session:
            self.assertEqual(len(session['messages']), 2)
        self.client.get('/clear')
        with self.client.session_transaction() as session:
            self.assertNotIn('messages', session)

    def test_followup_includes_previous_exchange(self):
        self.post('What is diabetes?')
        self.post('How is it treated?')
        self.assertEqual(self.calls[1]['chat_history'][0]['content'], 'What is diabetes?')
        self.assertEqual(len(self.calls[1]['chat_history']), 2)

    def test_runtime_groq_key_is_read_after_app_import(self):
        with patch('app.application.GROQ_API_KEY', None), patch.dict(os.environ, {'GROQ_API_KEY': 'runtime-test-key'}):
            response = self.post('What is diabetes?')
        self.assertEqual(response.status_code, 200)
        self.factory.assert_called_once()

    def test_large_exchange_stays_under_cookie_limit(self):
        self.factory.return_value.invoke.side_effect = lambda payload: {'result': secrets.token_hex(4000)}
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            for _ in range(6):
                response = self.post(secrets.token_hex(1900))
                self.assertEqual(response.status_code, 200)
                self.assertLess(len(response.headers['Set-Cookie']), 4093)
            self.assertFalse(any('cookie is too large' in str(w.message) for w in caught))
        with self.client.session_transaction() as session:
            self.assertGreaterEqual(len(session['messages']), 2)

    def test_failed_question_does_not_change_history(self):
        self.post('First question')
        self.factory.return_value.invoke.side_effect = RuntimeError('Test failure')
        self.assertEqual(self.post('Second question').status_code, 500)
        with self.client.session_transaction() as session:
            self.assertEqual(len(session['messages']), 2)

    def test_oversized_prompt_rejected_before_ai_call(self):
        self.assertEqual(self.post('x' * 4001).status_code, 400)
        self.factory.assert_not_called()

    def test_conversational_chain_rewrites_followup(self):
        from langchain_core.documents import Document
        from langchain_core.language_models.fake_chat_models import FakeListChatModel
        from langchain_core.runnables import RunnableLambda
        from app.components import retriever
        queries = []
        retrieval_options = {}
        def search(query):
            queries.append(query)
            return [Document(page_content='Diabetes is treated with medication.')]
        class Store:
            def as_retriever(self, **kwargs):
                retrieval_options.update(kwargs)
                return RunnableLambda(search)
        llm = FakeListChatModel(responses=['What treats diabetes?', 'Medication.'])
        with patch.object(retriever, 'load_vector_store', return_value=Store()), patch.object(retriever, 'load_llm', return_value=llm):
            chain = retriever.create_qa_chain(refresh=True)
            self.assertIsNotNone(chain)
            result = chain.invoke({'question': 'How is it treated?', 'chat_history': [
                {'role': 'user', 'content': 'What is diabetes?'},
                {'role': 'assistant', 'content': 'A metabolic condition.'},
            ]})
            self.assertEqual(queries, ['What treats diabetes?'])
            self.assertEqual(retrieval_options['search_kwargs']['k'], 5)
            self.assertEqual(result['result'], 'Medication.')
        retriever._qa_chain = None


if __name__ == '__main__':
    unittest.main()
