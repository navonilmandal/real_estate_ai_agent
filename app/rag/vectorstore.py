import os
from typing import Optional
from qdrant_client import QdrantClient
from langchain_qdrant import QdrantVectorStore
from app.config import settings
from app.rag.embeddings import GeminiEmbeddings

COLLECTION_NAME = "northstar_knowledge_base"


def get_qdrant_client() -> QdrantClient:
    url = settings.QDRANT_URL
    api_key = settings.QDRANT_API_KEY if settings.QDRANT_API_KEY else None

    if url.startswith("http://") or url.startswith("https://"):
        return QdrantClient(url=url, api_key=api_key)
    elif url == ":memory:":
        return QdrantClient(location=":memory:")
    else:
        # Local persistent directory path
        os.makedirs(url, exist_ok=True)
        return QdrantClient(path=url)


def get_vector_store(client: Optional[QdrantClient] = None) -> QdrantVectorStore:
    if client is None:
        client = get_qdrant_client()

    embeddings = GeminiEmbeddings()
    vector_store = QdrantVectorStore(
        client=client,
        collection_name=COLLECTION_NAME,
        embedding=embeddings,
    )
    return vector_store
