# AI-Powered RAG Agent for Incident Management

RAG-based agent that uses KEDB (Knowledge Error Database) articles and LLM integration to analyze recurring ServiceNow incidents, Dynatrace alerts, and server failures, then suggests root cause resolutions.

## Features

- **Retrieval-Augmented Generation (RAG)** using KEDB knowledge base
- Analyzes incidents from ServiceNow, Dynatrace, or manual input
- Returns structured root cause analysis and recommended resolutions
- Semantic search over knowledge base
- FastAPI REST API
- Dockerized and Helm-ready for Kubernetes
- Uses sentence-transformers for embeddings (local) + OpenAI for generation
- **Supports documents**: Drop PDF, DOCX, Markdown, or TXT files into `knowledge_base/docs/`

## Project Structure

```
ai-rag-incident-agent/
├── app/
│   ├── main.py          # FastAPI application
│   └── rag.py           # RAG agent logic
├── knowledge_base/
│   ├── kedb_articles.json  # Sample KEDB articles
│   └── docs/               # Drop your PDF/DOCX/MD/TXT documents here
├── helm/
│   └── ai-rag-incident-agent/  # Helm chart
├── Dockerfile
├── requirements.txt
└── README.md
```

## Prerequisites

- Python 3.11+
- Docker (for containerized runs)
- Kubernetes + Helm (for cluster deployment)
- OpenAI API key (for LLM generation)

## Local Development

### 1. Clone and Setup

```bash
git clone https://github.com/Marshall-S-Pillai/ai-rag-incident-agent.git
cd ai-rag-incident-agent

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Set Environment Variables

```bash
export OPENAI_API_KEY="sk-your-openai-key-here"
export LLM_MODEL="gpt-4o-mini"  # Optional, defaults to gpt-4o-mini
```

Or create a `.env` file:

```
OPENAI_API_KEY=sk-your-openai-key-here
LLM_MODEL=gpt-4o-mini
```

### 3. Run Locally

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API will be available at `http://localhost:8000`

### 4. Test the API

**Health check:**
```bash
curl http://localhost:8000/health
```

**Analyze an incident:**
```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "description": "Dynatrace alert: High CPU usage on payment service pods. ServiceNow incident INC0012345 - users reporting slow checkout. Pods restarting frequently.",
    "source": "dynatrace"
  }'
```

**Search KEDB:**
```bash
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "kubernetes pod crash loop memory",
    "k": 3
  }'
```

Interactive docs: `http://localhost:8000/docs`

## Docker

### Build

```bash
docker build -t ai-rag-incident-agent:latest .
```

### Run

```bash
docker run -p 8000:8000 \
  -e OPENAI_API_KEY="sk-your-key" \
  ai-rag-incident-agent:latest
```

## Kubernetes Deployment with Helm

### 1. Build and Push Image

```bash
# Build
docker build -t your-registry/ai-rag-incident-agent:1.0.0 .

# Push (example with Docker Hub or your registry)
docker tag ai-rag-incident-agent:latest your-registry/ai-rag-incident-agent:1.0.0
docker push your-registry/ai-rag-incident-agent:1.0.0
```

### 2. Update Helm Values

Edit `helm/ai-rag-incident-agent/values.yaml`:

```yaml
image:
  repository: your-registry/ai-rag-incident-agent
  tag: "1.0.0"

env:
  OPENAI_API_KEY: "sk-your-key"  # Use Kubernetes Secret in production
```

**Production tip:** Store the API key in a Kubernetes Secret:

```bash
kubectl create secret generic openai-secret \
  --from-literal=OPENAI_API_KEY=sk-your-key
```

Then reference it in the deployment template.

### 3. Install with Helm

```bash
# From the project root
helm install rag-incident ./helm/ai-rag-incident-agent \
  --set image.repository=your-registry/ai-rag-incident-agent \
  --set image.tag=1.0.0 \
  --set env.OPENAI_API_KEY="sk-your-key"
```

### 4. Access the Service

```bash
# Port-forward for testing
kubectl port-forward svc/rag-incident-ai-rag-incident-agent 8000:8000

# Or enable Ingress in values.yaml
```

### 5. Upgrade / Uninstall

```bash
helm upgrade rag-incident ./helm/ai-rag-incident-agent
helm uninstall rag-incident
```

## Example Incident Inputs

1. **Dynatrace + ServiceNow style:**
   ```
   Dynatrace: Memory pressure alert on node worker-3. Multiple pods OOMKilled. ServiceNow INC009876 - checkout service unavailable for 15 minutes.
   ```

2. **Server failure:**
   ```
   EC2 instance i-0abc123 crashed. CloudWatch shows disk full. Application logs stopped writing. Users unable to access API Gateway endpoints.
   ```

3. **Recurring incident:**
   ```
   Recurring SSL certificate expiration on AKS ingress. Last occurred 3 times in past month. Manual renewal required each time.
   ```

## Extending the Knowledge Base

You can extend the knowledge base in two ways:

### 1. Structured JSON Articles (existing)
Add more articles to `knowledge_base/kedb_articles.json` following the same schema.

### 2. Documents Folder (new)
Drop real documents into `knowledge_base/docs/`. Supported formats:

| Format | Extension | Notes |
|--------|-----------|-------|
| PDF | `.pdf` | Text is extracted automatically |
| Word | `.docx` | Text is extracted |
| Markdown | `.md` | Direct load |
| Plain text | `.txt` | Direct load |

**How to use:**
1. Place your KEDB documents (PDF runbooks, DOCX post-mortems, Markdown notes, etc.) into `knowledge_base/docs/`
2. Restart the application
3. The agent will automatically load, chunk, and embed them alongside the JSON articles

Example:
```bash
# Add your own documents
cp /path/to/runbook.pdf knowledge_base/docs/
cp /path/to/postmortem.docx knowledge_base/docs/
cp /path/to/notes.md knowledge_base/docs/

# Restart
uvicorn app.main:app --reload
```

A sample Markdown file is already included at `knowledge_base/docs/sample_kedb_note.md`.

**Note:** Long documents are automatically split into chunks for better retrieval.

## Architecture

```
Incident Description
        ↓
   Embeddings (sentence-transformers)
        ↓
   Similarity Search (ChromaDB)
        ↓
   Top-K results (JSON articles + document chunks)
        ↓
   LLM (OpenAI) + Context
        ↓
   Root Cause + Resolution Suggestions
```

## License

MIT
