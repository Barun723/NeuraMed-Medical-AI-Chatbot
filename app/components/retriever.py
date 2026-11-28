from app.components.llm import load_llm
from app.components.vector_store import load_vector_store
from app.common.logger import get_logger
from app.common.custom_exception import CustomException
from langchain_core.prompts import PromptTemplate, ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, AIMessage
from langchain.chains import create_history_aware_retriever, create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain

logger = get_logger(__name__)

_qa_chain = None

CPT = """
Answer the following medical Question in 2-3 lines maximum using only the information provided in the context.
Context:
{context}

Question:
{question}

Answer:
"""

def set_custom_prompt():
    return PromptTemplate(
        template=CPT,
        input_variables=["context", "question"]
    )

def create_qa_chain(refresh: bool = False):
    global _qa_chain
    if _qa_chain is not None and not refresh:
        return _qa_chain

    try:
        logger.info("Loading vector store for context")
        db = load_vector_store()

        if db is None:
            raise CustomException("Vector store not present or empty. Please ensure vectorstore/db_faiss exists.")

        llm = load_llm()

        if llm is None:
            raise CustomException("LLM not loaded. Please check your GROQ_API_KEY in .env.")

        rewrite_prompt = ChatPromptTemplate.from_messages([
            ("system", "Rewrite the latest question as a standalone question using the conversation. "
                       "Do not answer it. If it already stands alone, return it unchanged."),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
        ])
        retriever = create_history_aware_retriever(llm, db.as_retriever(search_kwargs={"k": 3}), rewrite_prompt)
        answer_prompt = ChatPromptTemplate.from_messages([
            ("system", "Answer the medical question in 2-3 lines using only this context. "
                       "If the context is insufficient, say so.\nContext: {context}"),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
        ])
        chain = create_retrieval_chain(retriever, create_stuff_documents_chain(llm, answer_prompt))
        qa_chain = ConversationalQA(chain)

        logger.info("Successfully created the QA chain")
        _qa_chain = qa_chain
        return _qa_chain
    except Exception as e:
        error_message = CustomException("failed to make QA chain: ", e)
        logger.exception("QA chain initialization failed")
        raise error_message from e

class ConversationalQA:
    def __init__(self, chain):
        self.chain = chain

    def invoke(self, payload):
        history = [
            HumanMessage(content=message["content"]) if message["role"] == "user"
            else AIMessage(content=message["content"])
            for message in payload.get("chat_history", [])
        ]
        response = self.chain.invoke({"input": payload["question"], "chat_history": history})
        return {"result": response["answer"]}
