import json
from langchain_core.tools import tool
from app.rag.retriever import search_knowledge_base as search_kb_func


@tool
def search_knowledge_base(query: str) -> str:
    """
    Search the Northstar Homes knowledge base for project details, pricing, floor plans, location, FAQs, sales policy, site visit policy, or objection handling rules.
    Use this tool whenever the customer asks a question about the project.
    Query can be in English, Hindi, or Hinglish.
    """
    results = search_kb_func(query=query, top_k=4)
    if not results:
        return json.dumps({"status": "empty", "message": "No relevant knowledge found."})

    chunks = []
    for r in results:
        chunks.append(f"--- Source: {r['source']} (Category: {r['category']}) ---\n{r['content']}")

    return "\n\n".join(chunks)
