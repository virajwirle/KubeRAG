import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    GROQ_MODEL = "llama-3.3-70b-versatile"
    GRAOQ_FALLBACK_API_KEY=os.getenv("GRAOQ_FALLBACK_API_KEY")

    PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
    PINECONE_INDEX_NAME = os.getenv("PINECONE_INDEX_NAME")
    PINECONE_HOST = os.getenv("PINECONE_HOST")
    PINECONE_NAMESPACE = os.getenv("PINECONE_NAMESPACE", "documents")

    GEMINI_API_KEY=os.getenv("GEMINI_API_KEY")

settings = Settings()
