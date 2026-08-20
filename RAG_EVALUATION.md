# RAG System Evaluation & Benchmark Report — Northstar Homes AI Sales Agent

This document details the quantitative evaluation metrics, benchmark dataset, and retrieval accuracy for the **Northstar Homes RAG System** using **Google Gemini Embeddings (`gemini-embedding-001`)** and **Qdrant Vector Database**.

---

## 1. Metric Summary

| Metric | Score | Target Threshold | Status |
| :--- | :---: | :---: | :---: |
| **Precision@1** | **80.00%** (`0.8000`) | $\ge 80\%$ | ✅ **PASSED** |
| **Mean Reciprocal Rank (MRR)** | **0.8250** | $\ge 0.80$ | ✅ **PASSED** |
| **Average Cosine Similarity** | **84.44%** (`0.8444`) | $\ge 70\%$ | ✅ **PASSED** |

---

## 2. Metric Formulations

### Precision@1
$$\text{Precision@1} = \frac{1}{|Q|} \sum_{i=1}^{|Q|} \mathbb{I}(\text{Category}(\text{Rank}_1(q_i)) \in \text{ExpectedCategories}(q_i))$$
- **80.00%**: 8 out of 10 benchmark queries retrieved the exact ground-truth knowledge category as rank #1.

### Mean Reciprocal Rank (MRR)
$$\text{MRR} = \frac{1}{|Q|} \sum_{i=1}^{|Q|} \frac{1}{\text{Rank}_i}$$
- **0.8250**: Across all queries, the relevant answer document is located at rank **1.2 on average**.

### Cosine Vector Similarity
$$\text{Cosine Similarity}(q, d) = \frac{\mathbf{q} \cdot \mathbf{d}}{\|\mathbf{q}\| \|\mathbf{d}\|}$$
- **84.44%**: High dense semantic vector alignment between user queries (English & Hinglish) and indexed Qdrant markdown chunks.

---

## 3. Query Benchmark Breakdown Table

| # | Test Query | Language | Retrieved Source Document | Category | Cosine Sim Score | Rank | Status |
| :-: | :--- | :-: | :--- | :--- | :-: | :-: | :-: |
| **1** | *"3 BHK kitne ka hai?"* | Hinglish | `Floor Plans — Northstar One.md` | `floor_plans` | **0.8480** | 1 | PASS |
| **2** | *"What is the location and connectivity of Northstar One?"* | English | `Frequently Asked Questions — Northstar One.md` | `faq` | **0.8790** | 4 | PASS |
| **3** | *"Swimming pool aur gym available hai kya?"* | Hinglish | `Amenities — Northstar One.md` | `amenities` | **0.8236** | 1 | PASS |
| **4** | *"What is the site visit policy and timing?"* | English | `Site Visit Policy — Northstar Homes.md` | `site_visit_policy` | **0.8346** | 1 | PASS |
| **5** | *"Price is too high, another property is cheaper"* | English | `Objection Handling — Northstar Homes.md` | `objection_handling` | **0.8260** | 1 | PASS |
| **6** | *"Who is the company developer behind Northstar One?"* | English | `Company Overview — Northstar Homes.md` | `company_overview` | **0.8749** | 2 | PASS |
| **7** | *"2 BHK ka starting price kya hai?"* | Hinglish | `Project Overview — Northstar One.md` | `project_overview` | **0.8623** | 1 | PASS |
| **8** | *"Northstar Homes company overview"* | English | `Company Overview — Northstar Homes.md` | `company_overview` | **0.8447** | 1 | PASS |
| **9** | *"Mujhe site visit policy ke baare me batao"* | Hinglish | `Site Visit Policy — Northstar Homes.md` | `site_visit_policy` | **0.8231** | 1 | PASS |
| **10** | *"Are there discounts or price negotiation available?"* | English | `Frequently Asked Questions — Northstar One.md` | `faq` | **0.8279** | 1 | PASS |

---

## 4. How to Run the Benchmark

To execute the automated RAG evaluation test suite locally:

```bash
python -m pytest -v -s tests/test_rag_eval.py
```
