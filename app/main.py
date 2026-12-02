import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from dotenv import load_dotenv

from app.rag import IncidentRAGAgent

load_dotenv()

app = FastAPI(
    title="AI-Powered RAG Agent for Incident Management",
    description="RAG-based agent using KEDB articles to analyze incidents and suggest root cause resolutions",
    version="1.0.0"
)

# Initialize RAG agent
rag_agent = IncidentRAGAgent()

class IncidentRequest(BaseModel):
    description: str
    source: Optional[str] = "manual"  # servicenow, dynatrace, manual

class IncidentResponse(BaseModel):
    analysis: str
    sources: List[dict]
    incident: str

class SearchRequest(BaseModel):
    query: str
    k: int = 3

@app.get("/")
async def root():
    return {
        "service": "AI-Powered RAG Agent for Incident Management",
        "status": "running",
        "endpoints": {
            "analyze": "/analyze",
            "search": "/search",
            "health": "/health"
        }
    }

@app.get("/health")
async def health():
    return {"status": "healthy", "knowledge_base": "loaded"}

@app.post("/analyze", response_model=IncidentResponse)
async def analyze_incident(request: IncidentRequest):
    """Analyze an incident and provide root cause + resolution suggestions."""
    try:
        result = rag_agent.analyze_incident(request.description)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")

@app.post("/search")
async def search_kedb(request: SearchRequest):
    """Search similar KEDB articles without full LLM analysis."""
    try:
        results = rag_agent.search_similar(request.query, k=request.k)
        return {"results": results, "query": request.query}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")

@app.get("/articles")
async def list_articles():
    """List all KEDB articles (metadata only)."""
    # Simple implementation - in production, query vectorstore
    return {"message": "Use /search endpoint for retrieval", "total_articles": 7}
