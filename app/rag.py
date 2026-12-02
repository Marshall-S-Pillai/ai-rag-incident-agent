import os
import json
from typing import List, Dict, Any
from pathlib import Path

from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_openai import ChatOpenAI
from langchain.chains import RetrievalQA
from langchain.prompts import PromptTemplate
from langchain.docstore.document import Document

class IncidentRAGAgent:
    def __init__(self, knowledge_base_path: str = "knowledge_base/kedb_articles.json"):
        self.knowledge_base_path = knowledge_base_path
        self.embeddings = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2"
        )
        self.vectorstore = None
        self.qa_chain = None
        self._initialize()

    def _load_documents(self) -> List[Document]:
        """Load KEDB articles and convert to LangChain documents."""
        with open(self.knowledge_base_path, "r") as f:
            data = json.load(f)
        
        documents = []
        for article in data["articles"]:
            content = f"""
Title: {article['title']}
Category: {article['category']}
Symptoms: {', '.join(article['symptoms'])}
Root Cause: {article['root_cause']}
Resolution: {article['resolution']}
Tags: {', '.join(article['tags'])}
            """.strip()
            
            metadata = {
                "id": article["id"],
                "title": article["title"],
                "category": article["category"],
                "tags": article["tags"]
            }
            documents.append(Document(page_content=content, metadata=metadata))
        
        return documents

    def _initialize(self):
        """Initialize vector store and QA chain."""
        documents = self._load_documents()
        
        # Create or load Chroma vector store
        persist_directory = "./chroma_db"
        self.vectorstore = Chroma.from_documents(
            documents=documents,
            embedding=self.embeddings,
            persist_directory=persist_directory
        )
        
        # Setup LLM (uses OPENAI_API_KEY from environment)
        llm = ChatOpenAI(
            model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
            temperature=0.1,
            api_key=os.getenv("OPENAI_API_KEY")
        )
        
        # Custom prompt for incident analysis
        prompt_template = """You are an expert SRE and Incident Management specialist.
Use the following KEDB (Knowledge Error Database) articles to analyze the incident and provide root cause analysis and recommended resolutions.

Context from KEDB:
{context}

Incident Details:
{question}

Provide a structured response with:
1. Most likely root cause(s)
2. Recommended immediate actions
3. Long-term preventive measures
4. Relevant KEDB article IDs referenced

If the context doesn't contain relevant information, state that clearly and provide general best practices.
Answer:"""
        
        PROMPT = PromptTemplate(
            template=prompt_template,
            input_variables=["context", "question"]
        )
        
        self.qa_chain = RetrievalQA.from_chain_type(
            llm=llm,
            chain_type="stuff",
            retriever=self.vectorstore.as_retriever(search_kwargs={"k": 3}),
            chain_type_kwargs={"prompt": PROMPT},
            return_source_documents=True
        )

    def analyze_incident(self, incident_description: str) -> Dict[str, Any]:
        """Analyze an incident using RAG and return structured response."""
        if not self.qa_chain:
            raise RuntimeError("RAG agent not initialized")
        
        result = self.qa_chain.invoke({"query": incident_description})
        
        sources = []
        for doc in result.get("source_documents", []):
            sources.append({
                "id": doc.metadata.get("id"),
                "title": doc.metadata.get("title"),
                "category": doc.metadata.get("category")
            })
        
        return {
            "analysis": result["result"],
            "sources": sources,
            "incident": incident_description
        }

    def search_similar(self, query: str, k: int = 3) -> List[Dict]:
        """Search for similar KEDB articles without LLM generation."""
        results = self.vectorstore.similarity_search_with_score(query, k=k)
        return [
            {
                "id": doc.metadata.get("id"),
                "title": doc.metadata.get("title"),
                "category": doc.metadata.get("category"),
                "score": float(score),
                "content_preview": doc.page_content[:300] + "..."
            }
            for doc, score in results
        ]
