import os

from langchain_community.embeddings import FastEmbedEmbeddings
from app.common.logger import get_logger
from app.common.custom_exception import CustomException
from app.config.config import BASE_DIR

logger = get_logger(__name__)

_embedding_model = None

def get_embedding_model():
    global _embedding_model
    if _embedding_model is not None:
        return _embedding_model
    try:
        logger.info("Initializing FastEmbed (ONNX) Embeddings model - no PyTorch required")
        # FastEmbed uses ONNX runtime and a ~67 MB model rather than PyTorch/sentence-transformers.
        # The model cache is bundled with the FAISS index so serverless cold starts need no download.
        cache_dir = os.path.join(BASE_DIR, "vectorstore", "fastembed")
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        model = FastEmbedEmbeddings(
            model_name="BAAI/bge-small-en-v1.5",  # 384-dimensional embeddings
            cache_dir=cache_dir,
        )
        logger.info("FastEmbed model initialized successfully")
        _embedding_model = model
        return _embedding_model
    except Exception as e:
        error_message = CustomException("Error initializing FastEmbed model: ", e)
        logger.error(str(error_message))
        raise error_message
