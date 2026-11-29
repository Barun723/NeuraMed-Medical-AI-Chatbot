import os
from langchain_community.document_loaders import DirectoryLoader, PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from app.common.logger import get_logger
from app.common.custom_exception import CustomException
from app.config.config import DATA_PATH,CHUNK_SIZE,CHUNK_OVERLAP

logger=get_logger(__name__)

def load_pdf():
    if not os.path.isdir(DATA_PATH):
        raise CustomException(f"Data path {DATA_PATH} does not exist.")
    try:
        logger.info(f"Loading PDF files from {DATA_PATH}")
        loader = DirectoryLoader(DATA_PATH, glob="*.pdf", loader_cls=PyPDFLoader)
        documents = loader.load()

        if not documents:
            raise CustomException(f"No readable PDF files found in {DATA_PATH}.")
        logger.info("Loaded %s PDF pages", len(documents))
        return documents
    except CustomException:
        raise
    except Exception as e:
        raise CustomException("Error loading PDF files: ", e) from e

def create_text_chunks(documents):
    if not documents:
        raise CustomException("No documents to split into chunks.")
    try:
        logger.info(f"Splitting documents into chunks with size {CHUNK_SIZE} and overlap {CHUNK_OVERLAP}")
        text_splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
        text_chunks = text_splitter.split_documents(documents)
        if not text_chunks:
            raise CustomException("PDFs did not contain text to index.")
        logger.info(f"Created {len(text_chunks)} text chunks")
        return text_chunks
    except CustomException:
        raise
    except Exception as e:
        raise CustomException("Error creating text chunks: ", e) from e