import pytest
from app.rag.ingestion import get_category_from_filename, load_and_chunk_documents


def test_category_from_filename():
    assert get_category_from_filename("pricing_and_payment.md") == "pricing"
    assert get_category_from_filename("amenities.md") == "amenities"
    assert get_category_from_filename("floor_plans.md") == "floor_plans"
    assert get_category_from_filename("objection_handling.md") == "objection_handling"


def test_chunking_documents():
    docs = load_and_chunk_documents("data/knowledge_base")
    assert len(docs) > 0
    for doc in docs:
        assert "source" in doc.metadata
        assert "category" in doc.metadata
        assert doc.metadata["project"] == "Northstar One"
