from typing import List, Dict, Any
from app.rag.vectorstore import get_vector_store


def search_knowledge_base(query: str, top_k: int = 4) -> List[Dict[str, Any]]:
    """
    Search Qdrant vector database for knowledge base chunks matching the query.
    Supports English, Hindi, and Hinglish queries seamlessly.
    """
    try:
        vector_store = get_vector_store()
        results = vector_store.similarity_search_with_score(query, k=top_k)

        formatted_results = []
        for doc, score in results:
            formatted_results.append({
                "content": doc.page_content,
                "source": doc.metadata.get("source", "unknown"),
                "category": doc.metadata.get("category", "general"),
                "project": doc.metadata.get("project", "Northstar One"),
                "score": float(score),
            })
        return formatted_results
    except Exception as e:
        print(f"Error searching knowledge base: {e}")
        return [{
            "content": "Knowledge base search temporary error. Please try again or ask for sales representative assistance.",
            "source": "error",
            "category": "error",
            "project": "Northstar One",
            "score": 0.0,
        }]
