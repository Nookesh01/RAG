from dotenv import load_dotenv
load_dotenv()
import os
#print("API KEY:", os.getenv("GROQ_API_KEY"))
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List

import uvicorn

from rag import RAGSystem

app = FastAPI(title="RAG QA System")

# Allow frontend to connect
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize RAG system once
# Initialize RAG system once
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise RuntimeError("❌ GROQ_API_KEY not set! Add it to your .env file.")
rag = RAGSystem(groq_api_key=GROQ_API_KEY)


# ─── Request Models ───────────────────────────────────────

class QuestionRequest(BaseModel):
    question: str
    chat_history: List[dict] = []   # [{"role":"user","text":"..."},...]

class WebsiteRequest(BaseModel):
    urls: List[str]

class RemoveRequest(BaseModel):
    filename: str


# ─── Routes ───────────────────────────────────────────────

@app.get("/")
def root():
    return {"status": "RAG backend is running ✅"}


@app.post("/upload-document")
async def upload_document(files: List[UploadFile] = File(...)):
    """Accept PDF, DOCX, TXT files and add to knowledge base."""
    results = []
    for file in files:
        ext = file.filename.split(".")[-1].lower()
        if ext not in ["pdf", "docx", "txt"]:
            raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}")

        content = await file.read()
        rag.add_document(filename=file.filename, content=content, ext=ext)
        results.append(file.filename)

    return {"message": f"{len(results)} document(s) added", "files": results}


@app.delete("/remove-document")
def remove_document(req: RemoveRequest):
    """Remove a document from the knowledge base."""
    success = rag.remove_document(req.filename)
    if not success:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"message": f"{req.filename} removed"}


@app.post("/add-website")
def add_website(req: WebsiteRequest):
    """Scrape websites and add to knowledge base."""
    added = []
    failed = []
    for url in req.urls:
        try:
            rag.add_website(url)
            added.append(url)
        except Exception as e:
            failed.append({"url": url, "error": str(e)})

    return {"added": added, "failed": failed}


@app.post("/ask")
def ask_question(req: QuestionRequest):
    """Answer a question using the RAG pipeline."""
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    result = rag.answer(
        question=req.question,
        chat_history=req.chat_history
    )

    return {
        "answer": result["answer"],
        "sources": result["sources"]
    }


@app.get("/documents")
def list_documents():
    """List all documents currently in the knowledge base."""
    return {"documents": rag.list_documents()}


@app.delete("/clear")
def clear_all():
    """Clear the entire knowledge base."""
    rag.clear()
    return {"message": "Knowledge base cleared"}


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True, timeout_keep_alive=120)
