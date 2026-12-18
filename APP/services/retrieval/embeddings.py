import time
import logfire
import math
import re
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from APP.config import settings

BATCH_SIZE= 50
_GEMINI_DIM = 3072
_FALLBACK_DIM = 768 # all-mpnet-base-v2


_active_model = None
_model_type:str | None = None   # 'gemini' or 'fallback'


def _probe_gemini():
    """Try one Embed call to verify whether gemini is reachable or not. Return model or None"""
    try:
        model = GoogleGenerativeAIEmbeddings(
            model = "models/gemini-embedding-2-preview",
            google_api_key = settings.GEMINI_API_KEY
        )
        model.embed_query("probe")
        logfire.info("Gemini Embeddings is Ready")
        return model
    except Exception as e:
        logfire.warning(f"Gemini probe failed:{e}. We Will use sentence-transformers fallback")
        return None


def _load_fallback():
    from sentence_transformers import SentenceTransformer
    logfire.info(f"Loading sentence-transformer fallback")
    return SentenceTransformer("all-mpnet-base-v2")

def _init():
    global _active_model , _model_type

    if _active_model is not None:
        return

    gemini = _probe_gemini()
    if gemini:
        _active_model = gemini
        _model_type = "gemini"

    else:
        _active_model= _load_fallback()
        _model_type = "fallback"
    

def get_embedding_dim()-> int:
    """Return the Vector Dimension for the active model"""
    _init()
    return _GEMINI_DIM if _model_type =="gemini" else _FALLBACK_DIM 


import re
import math
import time
import logfire

def _embed_batch(batch: list[str]) -> list[list[float]]:
    """Embed a batch of text using the active model"""

    if _model_type == "gemini":
        for attempt in range(5):
            try:
                return _active_model.embed_documents(batch)
            except Exception as e:
                err = str(e).lower()
                is_rate_limit = any(x in err for x in ("429", "rate limit", "quota exceeded", "resource_exhausted"))

                if is_rate_limit and attempt < 4:
                    match = re.search(r"retry in (\d+(?:\.\d+)?)s", err)
                    waits = math.ceil(float(match.group(1))) + 5 if match else 65

                    logfire.warning(
                        f"Gemini rate limit hit - retrying in {waits}s "
                        f"(attempt {attempt + 1}/5)."
                    )
                    time.sleep(waits)
                else:
                    logfire.error(f"Gemini Embedding failed: {e}")
                    raise

        raise RuntimeError("Gemini rate limit hit after 5 attempts")

    else:
        return _active_model.encode(batch, show_progress_bar=False).tolist()

def _embed_query(query:str)->list[float]:
    _init()
    if _model_type == "gemini":
     
        return _active_model.encode_query(query)
    return _active_model.encode([query])[0].tolist()

# Your embed_texts() function is responsible for taking a large list of text chunks,
#  dividing them into smaller batches, 
# generating embeddings for each batch and combining all the embeddings into a single list.
# This technique is called Batch Processing.
def embed_texts(texts:list[str]) -> list[list[float]]:
    _init()
    all_embeddings:list[list[float]] =[]
    for i in range(0 , len(texts),BATCH_SIZE):
        batch = texts[i : i + BATCH_SIZE] # This is called list slicing.
        with logfire.span("Embed batch", model =_model_type , start = i, size = len(batch)):
            all_embeddings.extend(_embed_batch(batch))

    return all_embeddings

# 8.2 Difference between append() and extend()
# This is particularly important for your embedding pipeline.
# Using append()
# a = [1, 2, 3]b = [4, 5, 6]a.append(b)print(a)
# Output:
# [1, 2, 3, [4, 5, 6]]
# Using extend()
# a = [1, 2, 3]b = [4, 5, 6]a.extend(b)print(a)
# Output:
# [1, 2, 3, 4, 5, 6]
