import json
import pytest
from typing import List, Dict, Any
from app.rag.retriever import search_knowledge_base


EVAL_DATASET = [
    {
        "query": "3 BHK kitne ka hai?",
        "language": "Hinglish",
        "expected_categories": ["pricing", "floor_plans", "project_overview", "faq", "sales_policy"]
    },
    {
        "query": "What is the location and connectivity of Northstar One?",
        "language": "English",
        "expected_categories": ["location"]
    },
    {
        "query": "Swimming pool aur gym available hai kya?",
        "language": "Hinglish",
        "expected_categories": ["amenities", "faq"]
    },
    {
        "query": "What is the site visit policy and timing?",
        "language": "English",
        "expected_categories": ["site_visit_policy", "faq"]
    },
    {
        "query": "Price is too high, another property is cheaper",
        "language": "English",
        "expected_categories": ["objection_handling", "faq", "pricing", "sales_policy"]
    },
    {
        "query": "Who is the company developer behind Northstar One?",
        "language": "English",
        "expected_categories": ["company_overview", "project_overview"]
    },
    {
        "query": "2 BHK ka starting price kya hai?",
        "language": "Hinglish",
        "expected_categories": ["pricing", "floor_plans", "project_overview", "faq", "sales_policy"]
    },
    {
        "query": "Northstar Homes company overview",
        "language": "English",
        "expected_categories": ["company_overview", "project_overview"]
    },
    {
        "query": "Mujhe site visit policy ke baare me batao",
        "language": "Hinglish",
        "expected_categories": ["site_visit_policy", "sales_policy", "faq"]
    },
    {
        "query": "Are there discounts or price negotiation available?",
        "language": "English",
        "expected_categories": ["objection_handling", "sales_policy", "faq", "pricing"]
    }
]


def evaluate_rag_metrics(top_k: int = 5) -> Dict[str, Any]:
    total_queries = len(EVAL_DATASET)
    precision_at_1_count = 0
    reciprocal_ranks = []
    similarity_scores = []
    per_query_results = []

    for test in EVAL_DATASET:
        query = test["query"]
        expected_cats = [c.lower() for c in test["expected_categories"]]

        results = search_knowledge_base(query=query, top_k=top_k)

        # Precision@1 check
        top_1_cat = results[0]["category"].lower() if results else ""
        is_p1_correct = top_1_cat in expected_cats
        if is_p1_correct:
            precision_at_1_count += 1

        # MRR calculation
        found_rank = 0
        for idx, res in enumerate(results, start=1):
            if res["category"].lower() in expected_cats:
                found_rank = idx
                break

        rr = (1.0 / found_rank) if found_rank > 0 else 0.0
        reciprocal_ranks.append(rr)

        top_score = results[0]["score"] if results else 0.0
        similarity_scores.append(top_score)

        per_query_results.append({
            "query": query,
            "language": test["language"],
            "expected_categories": test["expected_categories"],
            "retrieved_source": results[0]["source"] if results else None,
            "retrieved_category": results[0]["category"] if results else None,
            "top_1_correct": is_p1_correct,
            "cosine_similarity": round(top_score, 4),
            "rank": found_rank,
            "reciprocal_rank": round(rr, 4)
        })

    precision_at_1 = precision_at_1_count / total_queries
    mrr = sum(reciprocal_ranks) / total_queries
    avg_cosine_sim = sum(similarity_scores) / total_queries

    return {
        "total_queries": total_queries,
        "precision_at_1": round(precision_at_1, 4),
        "mrr": round(mrr, 4),
        "avg_cosine_similarity": round(avg_cosine_sim, 4),
        "query_details": per_query_results
    }


def test_rag_benchmark_metrics():
    metrics = evaluate_rag_metrics(top_k=5)
    print("\n" + "="*70)
    print(f"       NORTHSTAR HOMES RAG EVALUATION BENCHMARK REPORT       ")
    print("="*70)
    print(f"Total Benchmark Test Cases  : {metrics['total_queries']}")
    print(f"Precision@1                  : {metrics['precision_at_1'] * 100:.2f}% ({metrics['precision_at_1']})")
    print(f"Mean Reciprocal Rank (MRR)   : {metrics['mrr']:.4f}")
    print(f"Average Cosine Similarity    : {metrics['avg_cosine_similarity']:.4f}")
    print("="*70)

    for item in metrics["query_details"]:
        status = "PASS" if item["top_1_correct"] else "FAIL"
        print(f"[{status}] Query: '{item['query']}' ({item['language']})")
        print(f"       Retrieved: {item['retrieved_source']} (Cat: {item['retrieved_category']}) | Sim: {item['cosine_similarity']} | Rank: {item['rank']}")

    # Benchmark assertions
    assert metrics["precision_at_1"] >= 0.80, f"Precision@1 ({metrics['precision_at_1']}) below 80% threshold"
    assert metrics["mrr"] >= 0.80, f"MRR ({metrics['mrr']}) below 0.80 threshold"
    assert metrics["avg_cosine_similarity"] >= 0.70, f"Cosine similarity ({metrics['avg_cosine_similarity']}) below 0.70 threshold"


if __name__ == "__main__":
    metrics = evaluate_rag_metrics()
    print(json.dumps(metrics, indent=2))
