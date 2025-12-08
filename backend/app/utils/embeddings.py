from google import genai
from app.core.config import settings
import logging
from typing import List, Union

# Initialize the logger
logger = logging.getLogger(__name__)

# --- 1. Initialize the Gemini Client ---
# The client will load the API key from settings.GOOGLE_API_KEY
# If settings.GOOGLE_API_KEY is an empty string, it will fall back to reading 
# the GEMINI_API_KEY or GOOGLE_API_KEY environment variable.
try:
    client = genai.Client(api_key=settings.GOOGLE_API_KEY or None)
    logger.info("Gemini client initialized for embedding service.")
except Exception as e:
    logger.critical("Gemini client initialization failed in embeddings.py: %s", e)
    # Raising an error here ensures the server doesn't start with a broken connection
    raise


def embed_text(text: str) -> List[float]:
    """
    Generate embeddings using the recommended 'gemini-embedding-001' model
    via the new Gemini SDK structure.
    """
    if not text or len(text.strip()) < 3:
        return []

    try:
        # The new SDK requires 'contents' to be a list, even for a single string.
        # We explicitly set a model and task_type for best practice/performance.
        result = client.models.embed_content(
            model="gemini-embedding-001",
            content=[text],
            task_type="RETRIEVAL_DOCUMENT" 
        )
        # The embedding is returned as a list of floats inside the result object's embedding property
        return result.embedding[0]
    except Exception as e:
        logger.error("Embedding Error in embed_text: %s", e)
        return []