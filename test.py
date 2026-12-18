from pinecone import Pinecone
from APP.config import Settings
from APP.services.retrieval.embeddings import get_embedding_dim

client = Pinecone(
    api_key=Settings.PINECONE_API_KEY
)

index_info = client.indexes.describe(
    name=Settings.PINECONE_INDEX_NAME
)

print("Index Name:", index_info.name)
print("Index Status:", index_info.status)
print("Index Schema:", index_info.schema)
print("Schema Fields:", index_info.schema.fields)
print("Embedding Dimension:", get_embedding_dim())