# 🌐 Level 02: The HTTP Contract

## What are we building?

The same Vera from Level 01 — but now wrapped as an **HTTP service**, the shape AgentCore Runtime expects. We run it **locally** on port 8080 and test the two routes the Runtime relies on. No cloud yet: this level is about understanding the contract before we deploy it in Level 03.

## Key concepts

- **The HTTP service contract:** To run on AgentCore Runtime, an agent must be an HTTP server on `0.0.0.0:8080` exposing two routes:
  - **`POST /invocations`** — the work endpoint. Receives `{"prompt": "..."}`, runs the agent, returns the response.
  - **`GET /ping`** — the health check. Runtime calls it to confirm the agent is alive; returns `{"status": "Healthy"}`.
- **BedrockAgentCoreApp:** A wrapper from the `bedrock-agentcore` SDK that implements both routes for you. You add a `@app.entrypoint` function and `app.run()` serves the contract.

## Prerequisites

- Level 01 completed
- Workshop **venv active**, dependencies installed (`bedrock-agentcore` is in `requirements.txt`)

## Step 1: Wrap the agent

This level's folder is self-contained — it ships its own `agent.py` (with the wrapper) and a copy of `agent_tools.py`. Nothing to copy.

The only change vs Level 01 is the **wrapper** at the bottom of `agent.py`:

```python
app = BedrockAgentCoreApp()

@app.entrypoint
def invoke(payload, context=None):
    response = agent(payload.get("prompt", ""))
    return response.message["content"][0]["text"]

if __name__ == "__main__":
    app.run()   # Serves /invocations and /ping on 0.0.0.0:8080
```

Vera's logic is identical — we only gave her an HTTP "front door".

## Step 2: Run the HTTP service locally

```bash
cd level_02_http_contract
# starts the server on 0.0.0.0:8080
python agent.py
```

Leave it running. Open a second terminal for the next step.

## Step 3: Test the two routes

```bash
# Health check
curl localhost:8080/ping
# -> {"status": "Healthy"}

# Invoke the agent
curl -X POST localhost:8080/invocations \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Diseñá los casos de prueba para el login del sitio"}'
```

This is *exactly* what AgentCore Runtime will call once we deploy in Level 03. Stop the server with Ctrl+C when done.

## What changed?

| | Level 01 | Level 02 |
|---|---|---|
| Shape | Plain Python script | HTTP service (`/invocations`, `/ping`) |
| How you call it | `agent(prompt)` in code | `curl` over HTTP |
| New code | — | `BedrockAgentCoreApp` wrapper |
| Where it runs | Local | Still local — cloud comes in Level 03 |

## What's next

Level 03 deploys this HTTP service to AgentCore Runtime with the AgentCore CLI.

➡️ [Go to Level 03](../level_03_deploy/INSTRUCTIONS.md)

## Troubleshooting

| Error | Fix |
|---|---|
| `/ping` returns nothing | Make sure `app.run()` is at the bottom and the server is listening on 8080 |
| `Address already in use` | Port 8080 is taken by another process. Find it with `lsof -i :8080`. If it's an old run of your agent, stop it (Ctrl+C / `kill`). If it's something else (e.g. a `node` dev server), don't kill it — run on another port instead: change the last line to `app.run(port=8081)` and test with `curl localhost:8081/ping` |
| `ModuleNotFoundError: bedrock_agentcore` | Activate the venv and `pip install -r ../requirements.txt` |
