"""
RAG System — Core Logic
- Embeddings  : sentence-transformers (all-MiniLM-L6-v2)  [free, local]
- Vector Store: FAISS
- LLM         : Groq API (LLaMA3-8b)                      [free, fast]
- Loaders     : PyPDF2, python-docx, BeautifulSoup
"""

import io
import re
from typing import List, Dict

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
from groq import Groq
import requests
from bs4 import BeautifulSoup

# ── Optional document parsers ──────────────────────────────
try:
    import PyPDF2
    PDF_OK = True
except ImportError:
    PDF_OK = False

try:
    import docx
    DOCX_OK = True
except ImportError:
    DOCX_OK = False


# ── Constants ──────────────────────────────────────────────
EMBED_MODEL   = "sentence-transformers/all-MiniLM-L6-v2"
GROQ_MODEL = "llama-3.1-8b-instant"
CHUNK_SIZE    = 600
CHUNK_OVERLAP = 80
TOP_K         = 5


class RAGSystem:

    def __init__(self, groq_api_key: str):
        print("⏳ Loading embedding model...")
        self.embedder = SentenceTransformer(EMBED_MODEL)

        print("⏳ Connecting to Groq...")
        self.groq_client = Groq(api_key=groq_api_key)

        # FAISS index (dimension = 384 for MiniLM)
        self.dim   = 384
        self.index = faiss.IndexFlatL2(self.dim)

        # Parallel list to FAISS vectors
        self.chunks: List[Dict] = []

        # Track which sources are loaded
        self.sources: Dict[str, List[int]] = {}

        print("✅ RAG system ready!")


    # ── Text Chunking ──────────────────────────────────────

    def _chunk_text(self, text: str, source: str) -> List[Dict]:
        """Split text into overlapping chunks."""
        text   = re.sub(r'\s+', ' ', text).strip()
        chunks = []
        start  = 0
        while start < len(text):
            end   = start + CHUNK_SIZE
            chunk = text[start:end]
            if chunk.strip():
                chunks.append({"text": chunk, "source": source})
            start += CHUNK_SIZE - CHUNK_OVERLAP
        return chunks


    # ── Document Parsers ───────────────────────────────────

    def _parse_pdf(self, content: bytes) -> str:
        if not PDF_OK:
            raise ImportError("PyPDF2 not installed. Run: pip install PyPDF2")
        reader = PyPDF2.PdfReader(io.BytesIO(content))
        return "\n".join(
            page.extract_text() or "" for page in reader.pages
        )

    def _parse_docx(self, content: bytes) -> str:
        if not DOCX_OK:
            raise ImportError("python-docx not installed. Run: pip install python-docx")
        doc = docx.Document(io.BytesIO(content))
        return "\n".join(p.text for p in doc.paragraphs)

    def _parse_txt(self, content: bytes) -> str:
        return content.decode("utf-8", errors="ignore")


    # ── Add / Remove Sources ───────────────────────────────

    def add_document(self, filename: str, content: bytes, ext: str):
        """Parse document, chunk, embed and store in FAISS."""
        if ext == "pdf":
            text = self._parse_pdf(content)
        elif ext == "docx":
            text = self._parse_docx(content)
        elif ext == "txt":
            text = self._parse_txt(content)
        else:
            raise ValueError(f"Unsupported extension: {ext}")

        if not text.strip():
            raise ValueError("Document appears to be empty or unreadable.")

        self._add_chunks(text, source=filename)


    def add_website(self, url: str):
        """Scrape a webpage, chunk, embed and store."""
        headers = {"User-Agent": "Mozilla/5.0"}
        resp    = requests.get(url, headers=headers, timeout=10)
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")

        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()

        text = soup.get_text(separator=" ", strip=True)
        if not text.strip():
            raise ValueError("Could not extract text from the webpage.")

        self._add_chunks(text, source=url)


    def _add_chunks(self, text: str, source: str):
        """Embed chunks and add to FAISS index."""
        new_chunks = self._chunk_text(text, source)
        if not new_chunks:
            return

        texts      = [c["text"] for c in new_chunks]
        embeddings = self.embedder.encode(texts, show_progress_bar=False)
        embeddings = np.array(embeddings).astype("float32")

        start_idx = len(self.chunks)
        self.index.add(embeddings)
        self.chunks.extend(new_chunks)

        indices = list(range(start_idx, start_idx + len(new_chunks)))
        if source in self.sources:
            self.sources[source].extend(indices)
        else:
            self.sources[source] = indices


    def remove_document(self, filename: str) -> bool:
        """Mark chunks from this source as deleted."""
        if filename not in self.sources:
            return False

        indices_to_remove = set(self.sources.pop(filename))
        for i in indices_to_remove:
            self.chunks[i] = None

        self._rebuild_index()
        return True


    def _rebuild_index(self):
        """Rebuild FAISS index after deletions."""
        valid_chunks = [c for c in self.chunks if c is not None]
        self.chunks  = valid_chunks
        self.index   = faiss.IndexFlatL2(self.dim)

        new_sources: Dict[str, List[int]] = {}
        for i, chunk in enumerate(self.chunks):
            src = chunk["source"]
            new_sources.setdefault(src, []).append(i)
        self.sources = new_sources

        if valid_chunks:
            texts      = [c["text"] for c in valid_chunks]
            embeddings = self.embedder.encode(texts, show_progress_bar=False)
            embeddings = np.array(embeddings).astype("float32")
            self.index.add(embeddings)


    # ── Retrieval ──────────────────────────────────────────

    def _retrieve(self, query: str, top_k: int = TOP_K) -> List[Dict]:
        """Find the most relevant chunks for a query."""
        if self.index.ntotal == 0:
            return []

        query_emb = self.embedder.encode([query])
        query_emb = np.array(query_emb).astype("float32")

        k = min(top_k, self.index.ntotal)
        distances, indices = self.index.search(query_emb, k)

        results = []
        for idx in indices[0]:
            if 0 <= idx < len(self.chunks) and self.chunks[idx]:
                results.append(self.chunks[idx])
        return results


    # ── Answer Generation ──────────────────────────────────

    def answer(self, question: str, chat_history: List[Dict] = []) -> Dict:
        """Retrieve relevant chunks and generate an answer using Groq."""
        retrieved = self._retrieve(question)

        if not retrieved:
            return {
                "answer": "I don't have enough information to answer that. Please upload relevant documents or add website sources first.",
                "sources": []
            }

        # Build context
        context = "\n\n".join([c["text"] for c in retrieved])

        # Build chat history
        history_str = ""
        if chat_history:
            for msg in chat_history[-4:]:
                role = "User" if msg.get("role") == "user" else "Assistant"
                history_str += f"{role}: {msg.get('text','')}\n"

        # Prompt
        prompt = f"""You are a helpful AI assistant. Answer the question using ONLY the context provided below.
Give a clear, detailed and accurate answer.
If the answer is not in the context, say "I don't know based on the provided sources."

Context:
{context}

{f'Previous conversation:{chr(10)}{history_str}' if history_str else ''}
Question: {question}

Answer:"""

        # Call Groq API
        response = self.groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=512,
            temperature=0.2,   # low temp = more factual answers
        )

        answer_text = response.choices[0].message.content.strip()
        sources     = list(dict.fromkeys(c["source"] for c in retrieved))

        return {
            "answer": answer_text,
            "sources": sources
        }


    # ── Utilities ──────────────────────────────────────────

    def list_documents(self) -> List[str]:
        return list(self.sources.keys())

    def clear(self):
        self.index   = faiss.IndexFlatL2(self.dim)
        self.chunks  = []
        self.sources = {}