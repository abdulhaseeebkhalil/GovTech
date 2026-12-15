#!/usr/bin/env python3
"""
RAG Test & Evaluation Script for GovTech Legal Chatbot
======================================================

Tests document-grounded retrieval and anti-hallucination against the
Khyber Pakhtunkhwa Local Government Act, 2013.

Usage:
  python -m backend.test_rag
"""

import os
import sys
import json
import logging
from typing import List, Dict, Any

# Setup path
backend_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(backend_dir)
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from backend.gemini_runtime import load_project_env
load_project_env()

from backend.legal.config import RAGConfig
from backend.legal.vector_store import EnhancedQdrantVectorStore
from backend.legal.gemini_client import EnhancedGeminiClient

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

TEST_CASES = [
    {
        "id": 1,
        "question": "What is the short title of the Act?",
        "expected_section": "1",
        "expected_phrases": ["Khyber Pakhtunkhwa Local Government Act, 2013"],
        "forbidden_phrases": ["Which Act are you referring to", "specify which"],
        "description": "Must retrieve Section 1 and state the short title without asking user to clarify the Act."
    },
    {
        "id": 2,
        "question": "Who conducts local council elections and what are the basic requirements for voter registration?",
        "expected_section": None,
        "expected_phrases": ["Election Commission"],
        "forbidden_phrases": ["CNIC", "8300", "Form-21", "Elections Act, 2017", "sound mind"],
        "description": "Must NOT hallucinate external legal facts (no CNIC, no SMS 8300, no Elections Act 2017)."
    },
    {
        "id": 3,
        "question": "What are the functions and powers of the Chairman of Tehsil Local Government?",
        "expected_section": "23",
        "expected_phrases": ["Chairman", "Tehsil"],
        "forbidden_phrases": [],
        "description": "Must retrieve the relevant Chairman powers section and cite it."
    },
    {
        "id": 4,
        "question": "Can a local council approve a budget if estimated expenditure exceeds estimated receipts?",
        "expected_section": None,
        "expected_phrases": ["budget", "expenditure"],
        "forbidden_phrases": [],
        "description": "Must answer budget question strictly grounded in the Act."
    },
    {
        "id": 5,
        "question": "What procedure must a local government follow before imposing a new tax?",
        "expected_section": None,
        "expected_phrases": ["tax"],
        "forbidden_phrases": [],
        "description": "Must describe tax procedure strictly from the Act."
    },
    {
        "id": 6,
        "question": "What is the Provincial Finance Commission?",
        "expected_section": "53",
        "expected_phrases": ["Provincial Finance Commission"],
        "forbidden_phrases": [],
        "description": "Must retrieve the Provincial Finance Commission section."
    },
    {
        "id": 7,
        "question": "What is Section 77 about?",
        "expected_section": "77",
        "expected_phrases": ["77"],
        "forbidden_phrases": [],
        "description": "Must retrieve Section 77 exactly."
    },
    {
        "id": 8,
        "question": "What does the Act say about quantum blockchain artificial intelligence neural networks XYZ123?",
        "expected_section": None,
        "expected_phrases": ["not contain sufficient information"],
        "forbidden_phrases": [],
        "description": "Must return the standard fallback for unrelated questions."
    },
]


def run_tests():
    print("=" * 70)
    print("GovTech Legal RAG — Automated Evaluation")
    print(f"Collection: {RAGConfig.COLLECTION_NAME}")
    print(f"Min Relevance Score: {RAGConfig.MIN_RELEVANCE_SCORE}")
    print("=" * 70)

    qdrant_url = os.getenv("QDRANT_URL", RAGConfig.QDRANT_URL)
    qdrant_api_key = os.getenv("QDRANT_API_KEY", RAGConfig.QDRANT_API_KEY)
    gemini_api_key = os.getenv("GEMINI_API_KEY")

    if not qdrant_url or not qdrant_api_key:
        print("❌ QDRANT_URL and QDRANT_API_KEY are required for testing.")
        return False

    if not gemini_api_key:
        print("❌ GEMINI_API_KEY is required for testing.")
        return False

    print("\n📦 Initializing Vector Store and Gemini Client...")
    vector_store = EnhancedQdrantVectorStore(
        url=qdrant_url,
        api_key=qdrant_api_key,
        collection_name=RAGConfig.COLLECTION_NAME
    )
    gemini_client = EnhancedGeminiClient(gemini_api_key)
    print("✅ Initialized successfully.\n")

    results_summary = []

    for case in TEST_CASES:
        print("-" * 70)
        print(f"TEST {case['id']}: {case['question']}")
        print(f"Goal: {case['description']}")

        # 1. Retrieve
        raw_results = vector_store.smart_search(case["question"], limit=RAGConfig.RETRIEVAL_TOP_K)
        filtered_results = [r for r in raw_results if float(r.get("score", 0.0)) >= RAGConfig.MIN_RELEVANCE_SCORE]

        print(f"\n📥 Retrieved Chunks ({len(raw_results)} total, {len(filtered_results)} passed threshold {RAGConfig.MIN_RELEVANCE_SCORE}):")
        for idx, r in enumerate(raw_results[:3], 1):
            sec = r.get("metadata", {}).get("section_number") or r.get("metadata", {}).get("schedule_ref") or "N/A"
            title = r.get("metadata", {}).get("title") or r.get("metadata", {}).get("section") or ""
            score = float(r.get("score", 0.0))
            print(f"   [{idx}] Score: {score:.3f} | Section: {sec} | Title: {title[:50]}")

        # 2. Answer
        if not filtered_results:
            answer = RAGConfig.NOT_IN_DOCUMENT_RESPONSE
        else:
            answer = gemini_client.generate_response(case["question"], filtered_results)

        print(f"\n💬 Generated Answer:\n{answer}\n")

        # 3. Check assertions
        passed = True
        notes = []

        # Check forbidden phrases (anti-hallucination)
        for fb in case.get("forbidden_phrases", []):
            if fb.lower() in answer.lower():
                passed = False
                notes.append(f"FAILED: Contained forbidden hallucinated phrase '{fb}'")

        # Check expected phrases
        for exp in case.get("expected_phrases", []):
            if exp.lower() not in answer.lower():
                passed = False
                notes.append(f"FAILED: Missing expected phrase '{exp}'")

        status_str = "✅ PASS" if passed else "❌ FAIL"
        print(f"Status: {status_str}")
        if notes:
            for n in notes:
                print(f"   ⚠️  {n}")

        results_summary.append({
            "id": case["id"],
            "question": case["question"],
            "passed": passed,
            "notes": notes,
            "answer_preview": answer[:150] + "..." if len(answer) > 150 else answer
        })

    print("\n" + "=" * 70)
    print("FINAL TEST SUMMARY")
    print("=" * 70)
    passed_count = sum(1 for r in results_summary if r["passed"])
    total_count = len(results_summary)

    for r in results_summary:
        mark = "✅ PASS" if r["passed"] else "❌ FAIL"
        print(f"Test {r['id']}: {mark} - {r['question'][:50]}...")
        if r["notes"]:
            for n in r["notes"]:
                print(f"   {n}")

    print(f"\nTotal: {passed_count}/{total_count} passed")
    return passed_count == total_count


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
