import os
from typing import List
from langchain_core.embeddings import Embeddings
from app.config import settings


class GeminiEmbeddings(Embeddings):
    """
    LangChain compatible embeddings class for Google Gemini text embedding models.
    Default model: gemini-embedding-001
    """

    def __init__(self, api_key: str = None, model: str = None):
        self.api_key = api_key or settings.GEMINI_API_KEY
        self.model = model or settings.GEMINI_EMBEDDING_MODEL or "gemini-embedding-001"

    def _embed(self, text: str) -> List[float]:
        if not self.api_key or self.api_key.startswith("your_"):
            raise ValueError(
                "GEMINI_API_KEY is not configured. Please set GEMINI_API_KEY in your .env file."
            )

        errors = []

        # 1. Try google.generativeai SDK
        try:
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)
            model_name = self.model if self.model.startswith("models/") else f"models/{self.model}"
            result = genai.embed_content(
                model=model_name,
                content=text,
                task_type="retrieval_document",
            )
            if "embedding" in result:
                return result["embedding"]
        except Exception as e1:
            errors.append(f"google.generativeai error: {str(e1)}")

        # 2. Try google.genai SDK
        try:
            from google import genai
            client = genai.Client(api_key=self.api_key)
            response = client.models.embed_content(
                model=self.model,
                contents=text,
            )
            if hasattr(response, "embedding") and hasattr(response.embedding, "values"):
                return response.embedding.values
            elif isinstance(response, dict) and "embedding" in response:
                return response["embedding"]["values"]
        except Exception as e2:
            errors.append(f"google.genai error: {str(e2)}")

        raise RuntimeError(
            f"Failed to generate embeddings with model '{self.model}' via Gemini API: {'; '.join(errors)}"
        )

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> List[float]:
        return self._embed(text)
