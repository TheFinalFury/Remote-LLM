# Remote LLM

A simple server-client setup where the LLM runs on the server and clients send messages over HTTP.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### LLM backend

**Ollama (default)** — install [Ollama](https://ollama.com), pull a model, and start the server:

```bash
ollama pull llama3.2
```

**OpenAI-compatible API** — set in `.env`:

```
LLM_PROVIDER=openai
OPENAI_API_KEY=your-key-here
```

## Run

**Server** (on the machine with the LLM):

```bash
uvicorn server.main:app --host 0.0.0.0 --port 8000
```

**Client** (from any machine that can reach the server):

```bash
# Single message
python client/client.py -m "Hello, what can you do?"

# Interactive chat
python client/client.py

# Remote server
python client/client.py -s http://192.168.1.10:8000 -m "Hello"
```

## API

`POST /chat`

```json
{ "message": "Your question here" }
```

Response:

```json
{ "response": "LLM reply here" }
```
