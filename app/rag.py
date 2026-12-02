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
from langchain.text_splitter import RecursiveCharacterTextSplitter

# Document loaders
from langchain_community.document_loaders import (
    PyPDFLoader,
    Docx2txtLoader,
    TextLoader,
    UnstructuredMarkdownLoader,
)

class IncidentRAGAgent:
    def __init__(
        self,
        knowledge_base_path: str = "knowledge_base/kedb_articles.json",
        docs_folder: str = "knowledge_base/docs",
    ):
        self.knowledge_base_path = knowledge_base_path
        self.docs_folder = Path(docs_folder)
        self.embeddings = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2"
        )
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=800,
            chunk_overlap=100,
            separators=["\n\n", "\n", ". ", " ", ""],
        )
        self.vectorstore = None
        self.qa_chain = None
        self._initialize()

    def _load_json_articles(self) -> List[Document]:
        """Load structured KEDB articles from JSON."""
        documents = []
        if not Path(self.knowledge_base_path).exists():
            return documents

        with open(self.knowledge_base_path, "r") as f:
            data = json.load(f)

        for article in data.get("articles", []):
            content = f"""
Title: {article.get('title', 'Untitled')}
Category: {article.get('category', 'General')}
Symptoms: {', '.join(article.get('symptoms', []))}
Root Cause: {article.get('root_cause', '')}
Resolution: {article.get('resolution', '')}
Tags: {', '.join(article.get('tags', []))}
            """.strip()

            metadata = {
                "source": "kedb_json",
                "id": article.get("id"),
                "title": article.get("title"),
                "category": article.get("category"),
                "tags": article.get("tags", []),
            }
            documents.append(Document(page_content=content, metadata=metadata))

        return documents

    def _load_folder_documents(self) -> List[Document]:
        """Load PDF, DOCX, Markdown, and TXT files from the docs folder."""
        documents = []
        if not self.docs_folder.exists():
            self.docs_folder.mkdir(parents=True, exist_ok=True)
            return documents

        supported = {
            ".pdf": PyPDFLoader,
            ".docx": Docx2txtLoader,
            ".md": UnstructuredMarkdownLoader,
            ".txt": TextLoader,
        }

        for file_path in self.docs_folder.rglob("*"):
            if not file_path.is_file():
                continue

            suffix = file_path.suffix.lower()
            loader_cls = supported.get(suffix)
            if not loader_cls:
                continue

            try:
                loader = loader_cls(str(file_path))
                raw_docs = loader.load()
                for doc in raw_docs:
                    doc.metadata.update({
                        "source": "document",
                        "file_name": file_path.name,
                        "file_path": str(file_path.relative_to(self.docs_folder)),
                    })
                # Chunk long documents
                chunks = self.text_splitter.split_documents(raw_docs)
                documents.extend(chunks)
            except Exception as e:
                print(f"Warning: Failed to load {file_path}: {e}")

        return documents

    def _load_documents(self) -> List[Document]:
        """Load both JSON KEDB articles and documents from folder."""
        json_docs = self._load_json_articles()
        folder_docs = self._load_folder_documents()
        all_docs = json_docs + folder_docs
        print(f"Loaded {len(json_docs)} JSON articles + {len(folder_docs)} document chunks = {len(all_docs)} total")
        return all_docs

    def _initialize(self):
        """Initialize vector store and QA chain."""
        documents = self._load_documents()

        if not documents:
            raise RuntimeError("No documents found in knowledge base or docs folder")

        persist_directory = "./chroma_db"
        self.vectorstore = Chroma.from_documents(
            documents=documents,
            embedding=self.embeddings,
            persist_directory=persist_directory,
        )

        llm = ChatOpenAI(
            model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
            temperature=0.1,
            api_key=os.getenv("OPENAI_API_KEY"),
        )

        prompt_template = """You are an expert SRE and Incident Management specialist.
Use the following knowledge base content (KEDB articles and uploaded documents) to analyze the incident and provide root cause analysis and recommended resolutions.

Context from Knowledge Base:
{context}

Incident Details:
{question}

Provide a structured response with:
1. Most likely root cause(s)
2. Recommended immediate actions
3. Long-term preventive measures
4. Relevant sources referenced (article IDs or document names)

If the context doesn't contain relevant information, state that clearly and provide general best practices.
Answer:"""

        PROMPT = PromptTemplate(
            template=prompt_template,
            input_variables=["context", "question"],
        )

        self.qa_chain = RetrievalQA.from_chain_type(
            llm=llm,
            chain_type="stuff",
            retriever=self.vectorstore.as_retriever(search_kwargs={"k": 4}),
            chain_type_kwargs={"prompt": PROMPT},
            return_source_documents=True,
        )

    def analyze_incident(self, incident_description: str) -> Dict[str, Any]:
        """Analyze an incident using RAG and return structured response."""
        if not self.qa_chain:
            raise RuntimeError("RAG agent not initialized")

        result = self.qa_chain.invoke({"query": incident_description})

        sources = []
        for doc in result.get("source_documents", []):
            meta = doc.metadata
            sources.append({
                "id": meta.get("id"),
                "title": meta.get("title") or meta.get("file_name"),
                "category": meta.get("category"),
                "source_type": meta.get("source"),
                "file_name": meta.get("file_name"),
            })

        return {
            "analysis": result["result"],
            "sources": sources,
            "incident": incident_description,
        }

    def search_similar(self, query: str, k: int = 4) -> List[Dict]:
        """Search for similar knowledge base content without LLM generation."""
        results = self.vectorstore.similarity_search_with_score(query, k=k)
        return [
            {
                "id": doc.metadata.get("id"),
                "title": doc.metadata.get("title") or doc.metadata.get("file_name"),
                "category": doc.metadata.get("category"),
                "source_type": doc.metadata.get("source"),
                "file_name": doc.metadata.get("file_name"),
                "score": float(score),
                "content_preview": doc.page_content[:300] + "...",
            }
            for doc, score in results
        ]
