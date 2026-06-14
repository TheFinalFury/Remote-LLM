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
sudo systemctl enable --now ollama   # Linux
```

**OpenAI-compatible API** — set in `.env`:

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=your-key-here
```

## Run

**Server** (on the machine with the LLM):

```bash
python -m server
```

Or manually:

```bash
uvicorn server.main:app --host 0.0.0.0 --port 8000
```

Host and port come from `.env` (`HOST`, `PORT`).

**Client** (from any machine that can reach the server):

```bash
# Single message
python client/client.py -m "Hello, what can you do?"

# Interactive chat
python client/client.py

# Remote server (use the server's LAN IP, not localhost)
python client/client.py -s http://192.168.1.19:8000 -m "Hello"

# Streaming response
python client/client.py --stream -m "Tell me a story"

# With API key (when API_KEY is set on the server)
python client/client.py --api-key your-secret-key -m "Hello"
```

### Remote access checklist

1. Start the server with `HOST=0.0.0.0` (default).
2. Use the server's LAN IP on the client, not `localhost`.
3. Allow port `8000` through the server firewall if enabled.
4. Ensure both machines are on the same network (guest Wi-Fi often blocks LAN access).
5. Set `API_KEY` in `.env` before exposing the server on a network.

## API

### `GET /health`

Basic liveness check.

```json
{ "status": "ok", "provider": "ollama" }
```

### `GET /health/ready`

Checks that the configured LLM backend is reachable.

```json
{ "status": "ok", "provider": "ollama", "backend": "reachable" }
```

### `POST /chat`

Single message (legacy):

```json
{ "message": "Your question here" }
```

Multi-turn conversation:

```json
{
  "messages": [
    { "role": "system", "content": "You are helpful." },
    { "role": "user", "content": "Hello" }
  ]
}
```

Response:

```json
{ "response": "LLM reply here" }
```

### `POST /chat/stream`

Same request body as `/chat`. Returns Server-Sent Events:

```
data: {"content": "Hello"}
data: [DONE]
```

Optional header when auth is enabled:

```
X-API-Key: your-secret-key
```

## Configuration

See `.env.example` for all options:

| Variable | Default | Description |
|----------|---------|-------------|
| `HOST` | `0.0.0.0` | Bind address |
| `PORT` | `8000` | Server port |
| `LLM_PROVIDER` | `ollama` | `ollama` or `openai` |
| `LLM_TIMEOUT_SECONDS` | `120` | Backend request timeout |
| `MAX_MESSAGE_LENGTH` | `32000` | Max characters per message |
| `OLLAMA_KEEP_ALIVE` | `5m` | How long Ollama keeps the model loaded |
| `API_KEY` | empty | Require `X-API-Key` header when set |
| `CORS_ORIGINS` | `*` | Comma-separated allowed origins |
| `RATE_LIMIT` | `60/minute` | Per-IP limit for chat endpoints |

## Tests

```bash
pytest
```
