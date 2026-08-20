import os
import glob
from typing import List
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from qdrant_client.http import models as rest
from app.rag.embeddings import GeminiEmbeddings
from app.rag.vectorstore import get_qdrant_client, COLLECTION_NAME
from app.config import settings
from langchain_qdrant import QdrantVectorStore


def get_category_from_filename(filename: str) -> str:
    fname = os.path.basename(filename).lower()
    if "amenities" in fname:
        return "amenities"
    elif "floor" in fname or "plan" in fname:
        return "floor_plans"
    elif "pricing" in fname or "payment" in fname:
        return "pricing"
    elif "faq" in fname or "frequently" in fname:
        return "faq"
    elif "objection" in fname:
        return "objection_handling"
    elif "sales" in fname:
        return "sales_policy"
    elif "site" in fname or "visit" in fname:
        return "site_visit_policy"
    elif "location" in fname or "connectivity" in fname:
        return "location"
    elif "company" in fname:
        return "company_overview"
    elif "project" in fname:
        return "project_overview"
    return "general"


def verify_embeddings_ready() -> bool:
    """
    Pre-flight check to verify if Gemini API key and embedding model are configured.
    """
    if not settings.GEMINI_API_KEY or settings.GEMINI_API_KEY.startswith("your_"):
        print("\n========================================================")
        print("[ERROR] GEMINI_API_KEY IS MISSING OR NOT CONFIGURED IN .env")
        print("========================================================")
        print("How to enable Google Gemini Embeddings (`gemini-embedding-001`):")
        print("1. Get a Gemini API key from Google AI Studio: https://aistudio.google.com/")
        print("2. Open your `.env` file in the project root")
        print("3. Set: GEMINI_API_KEY=AIzaSy...")
        print("4. Set: GEMINI_EMBEDDING_MODEL=gemini-embedding-001")
        print("5. Re-run: python -m app.rag.ingestion")
        print("========================================================\n")
        return False

    print(f"Checking Gemini Embedding model: {settings.GEMINI_EMBEDDING_MODEL}...")
    try:
        embeddings = GeminiEmbeddings()
        test_vec = embeddings.embed_query("Northstar One property embedding test")
        print(f"[OK] Gemini Embeddings verified! Vector dimension: {len(test_vec)}")
        return True
    except Exception as e:
        print(f"[ERROR] Error testing Gemini embedding: {e}")
        return False


def load_and_chunk_documents(knowledge_base_dir: str = "data/knowledge_base") -> List[Document]:
    md_files = glob.glob(os.path.join(knowledge_base_dir, "*.md"))
    if not md_files:
        raise FileNotFoundError(f"No markdown documents found in '{knowledge_base_dir}'")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=600,
        chunk_overlap=100,
        separators=["\n## ", "\n### ", "\n---", "\n\n", "\n", " "]
    )

    documents = []
    for file_path in md_files:
        filename = os.path.basename(file_path)
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()

        category = get_category_from_filename(filename)
        chunks = splitter.split_text(content)

        for i, chunk in enumerate(chunks):
            doc = Document(
                page_content=chunk.strip(),
                metadata={
                    "source": filename,
                    "category": category,
                    "project": "Northstar One",
                    "chunk_id": f"{category}_{i}"
                }
            )
            documents.append(doc)

    return documents


def run_ingestion(knowledge_base_dir: str = "data/knowledge_base"):
    # Pre-flight check
    if not verify_embeddings_ready():
        print("Stopping ingestion until GEMINI_API_KEY is configured.")
        return

    print(f"Loading knowledge base documents from {knowledge_base_dir}...")
    documents = load_and_chunk_documents(knowledge_base_dir)
    print(f"Created {len(documents)} document chunks.")

    print("Initializing Gemini Embeddings (gemini-embedding-001)...")
    embeddings = GeminiEmbeddings()

    print("Connecting to Qdrant vector store...")
    client = get_qdrant_client()

    print(f"Ingesting chunks into Qdrant collection '{COLLECTION_NAME}'...")
    if client.collection_exists(COLLECTION_NAME):
        client.delete_collection(COLLECTION_NAME)

    sample_embedding = embeddings.embed_query("test sample query")
    vector_dim = len(sample_embedding)

    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=rest.VectorParams(
            size=vector_dim,
            distance=rest.Distance.COSINE
        )
    )

    vector_store = QdrantVectorStore(
        client=client,
        collection_name=COLLECTION_NAME,
        embedding=embeddings,
    )
    vector_store.add_documents(documents)

    print(f"SUCCESS: Successfully ingested {len(documents)} markdown chunks into Qdrant vector database!")


if __name__ == "__main__":
    run_ingestion()
