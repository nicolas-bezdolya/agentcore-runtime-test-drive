# 🆚 Level 04: Model Versions

## What are we building?

Same Vera from Level 03 — but now we treat her like a real production service: **versions**. We ship a fast, cheap **v1** (Haiku) and a thorough **v2** (Sonnet), keep production pinned to a stable version, promote when v2 looks good, and **roll back instantly** if it doesn't. No browser, no container — just how Runtime versions an agent.

This is the lightest level after the first deploy: it runs entirely on the CodeZip Vera you already shipped in Level 03.

## Key concepts

- **Automatic versioning:** AgentCore versions a Runtime for you. Creating it made **V1**; **every `agentcore deploy` after a code change makes a new immutable version** (V2, V3, …). You don't number them — AWS does.
- **Endpoints reference versions:** the built-in **`DEFAULT`** endpoint always points to the **latest** version (your "dev"). **Custom endpoints** (like `prod`) point to a **specific** version and only move when you tell them to.
- **Blue-green:** deploy v2 → `DEFAULT` jumps to V2 while `prod` stays on V1. You test V2 on `DEFAULT` with real traffic isolated from production, then **promote** `prod` to V2.
- **Rollback is a pointer change:** if V2 misbehaves, point `prod` back to V1 — **no rebuild, no redeploy**, instant.
- **Lifecycle, not code:** these are control-plane operations. The **AgentCore CLI** handles the agent (`deploy` = new version); the **AWS CLI** manages endpoints (create / repoint / list).

## Prerequisites

- Level 03 completed — you have the deployed `vera` CodeZip runtime (that's **V1**)
- A **Claude Sonnet** model enabled in your Bedrock console (we use it for v2). Check **Bedrock → Model access**.
- `export AWS_REGION=<your-region>` and your AWS profile active

## Step 1: See where you stand

Everything runs inside the Level 03 project:

```bash
cd vera
agentcore status
```

You have one version (**V1**) and the `DEFAULT` endpoint pointing at it. Grab the runtime id for the AWS CLI calls:

```bash
RUNTIME_ID=$(agentcore status | grep -oE 'runtime/[^ )]+' | head -1 | sed 's#runtime/##')
echo "$RUNTIME_ID"
```

## Step 2: Pin a `prod` endpoint to V1

`DEFAULT` will follow whatever you deploy next — so before shipping v2, create a **stable `prod` endpoint** locked to V1. This is your production baseline.

```bash
aws bedrock-agentcore-control create-agent-runtime-endpoint \
  --agent-runtime-id "$RUNTIME_ID" \
  --name prod \
  --agent-runtime-version 1 \
  --region "$AWS_REGION"
```

Now: `DEFAULT` = V1 (latest) and `prod` = V1. Both on V1 for the moment.

## Step 3: Ship v2 — the thorough Vera (Sonnet)

Swap Vera's model from Haiku (fast/cheap) to Sonnet (more thorough). Edit `vera/app/vera/main.py` and change the model id:

```python
# v1 (Haiku) — fast and cheap:
# model = BedrockModel(model_id="us.anthropic.claude-haiku-4-5-20251001-v1:0")

# v2 (Sonnet) — thorough. Use the Sonnet inference profile enabled in YOUR account
# (check Bedrock → Model access; the id below is an example, confirm it):
model = BedrockModel(model_id="us.anthropic.claude-sonnet-4-5-20250929-v1:0")
```

> Any config change creates a new version — even just the system prompt. We change the model because that's the real-world "fast vs thorough" tradeoff you'd version.

Deploy. This **creates V2**, and `DEFAULT` auto-jumps to it:

```bash
agentcore deploy
```

State now: `DEFAULT` = **V2**, `prod` = **V1** (untouched). That's blue-green — production is still on the version you trust.

## Step 4: Test V2 on DEFAULT, prod stays safe

`agentcore invoke` hits the **`DEFAULT`** endpoint — so this exercises **V2**:

```bash
agentcore invoke "Diseñá los casos de prueba para el checkout del sitio, con casos borde"
```

Compare against what `prod` (still V1) would answer, and confirm where each endpoint points:

```bash
aws bedrock-agentcore-control list-agent-runtime-endpoints \
  --agent-runtime-id "$RUNTIME_ID" --region "$AWS_REGION"
```

> `agentcore invoke` always targets `DEFAULT`. To send a request to `prod` specifically, call the data-plane API with the endpoint as the **qualifier** (`aws bedrock-agentcore invoke-agent-runtime --qualifier prod ...`). For this level we focus on the version pointers, which is where the blue-green/rollback story lives.

## Step 5: Promote prod to V2

V2 looks good? Move production to it — a pointer change, no redeploy:

```bash
aws bedrock-agentcore-control update-agent-runtime-endpoint \
  --agent-runtime-id "$RUNTIME_ID" \
  --endpoint-name prod \
  --agent-runtime-version 2 \
  --region "$AWS_REGION"
```

Now `prod` = V2. Production is on the thorough Vera.

## Step 6: Roll back (the payoff)

Say V2 turns out too slow or expensive in production. Rolling back is **instant** — just repoint `prod` to V1. No rebuild, no redeploy:

```bash
aws bedrock-agentcore-control update-agent-runtime-endpoint \
  --agent-runtime-id "$RUNTIME_ID" \
  --endpoint-name prod \
  --agent-runtime-version 1 \
  --region "$AWS_REGION"
```

`prod` is back on the fast V1 in seconds, while V2 still exists on `DEFAULT` for you to keep iterating. List the versions to see both are alive:

```bash
aws bedrock-agentcore-control list-agent-runtime-versions \
  --agent-runtime-id "$RUNTIME_ID" --region "$AWS_REGION"
```

## What changed?

| | Level 03 | Level 04 |
|---|---|---|
| Versions | one deploy, one runtime | V1 + V2, both immutable and live |
| Endpoints | just `DEFAULT` | `DEFAULT` (latest) + `prod` (pinned) |
| Promote / roll back | redeploy | repoint an endpoint — instant, no redeploy |
| Who does what | CLI deploys | CLI deploys (new version) + AWS CLI moves endpoints |

## What's next

Level 05 deploys the same agent as a **container** with the CLI — Vera grows a real browser, which needs system libraries, so one flag (`--build Container`) packages her as a Docker image instead of CodeZip.

➡️ [Go to Level 05](../level_05_deploy_container/INSTRUCTIONS.md)

## Troubleshooting

| Error | Fix |
|---|---|
| `agentcore status` shows nothing | Run it inside the `vera/` project from Level 03 (`cd vera`) |
| `ResourceNotFoundException` on the endpoint call | Check `$RUNTIME_ID` is set (`echo $RUNTIME_ID`) and `$AWS_REGION` matches where you deployed |
| Deploy didn't create a new version | A version is only created when something changed — make sure you saved `main.py` before `agentcore deploy` |
| Model access / `AccessDenied` on invoke | Enable the Sonnet model in **Bedrock → Model access**, and use an id available in your region |
| `prod` still answers like the old version | Endpoint updates aren't instant-status — wait for it to leave `UPDATING` (`list-agent-runtime-endpoints`) |
