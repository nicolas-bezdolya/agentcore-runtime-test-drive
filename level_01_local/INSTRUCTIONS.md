# 🔍 Level 01: Local

## What are we building?

A QA agent called **Vera** that runs on your laptop. You describe a web app, and she designs test cases for it — happy paths, edge cases, security checks. She doesn't touch the real site yet; she *thinks* like a QA engineer reading a spec.

The app under test throughout the workshop is **[saucedemo.com](https://www.saucedemo.com)**, a demo e-commerce site widely used to practice UI testing.

## Key concepts

- **Strands Agent:** An open-source SDK from AWS for building AI agents. An "agent" is an AI that can call tools (functions) to do things, not just chat.
- **BedrockModel:** Connects the agent to a foundation model (like Claude) on Amazon Bedrock.
- **Tools (`@tool`):** Python functions the agent can call. Vera has `get_app_spec`, which returns the spec of the app under test so she can design against real fields and flows.
- **System Prompt:** Instructions that define Vera's personality and how she works.

## Why doesn't Vera visit the site yet?

A QA engineer often designs test cases from a **spec or user story before ever opening the app**. That's exactly Level 01: Vera reasons from the spec we give her through `get_app_spec` — which describes saucedemo's pages, the different user personas (standard, locked, problem, performance-glitch...), fields, and expected behaviors. She gets the ability to actually drive a real browser later, in Level 06.

## Prerequisites

- **Python 3.10+** with the workshop **venv created and activated** (see [main README](../README.md) → Prerequisites)
- Dependencies installed inside the venv: `pip install -r ../requirements.txt`
- AWS credentials configured (the model runs on Bedrock)

> Make sure your venv is active — your prompt should show `(.venv)`. Set your profile if you haven't: `export AWS_PROFILE=<your-profile>`

## Step 1: Run Vera

Everything Vera needs is in this folder (`agent.py` + `agent_tools.py`), so just run it in place:

```bash
cd level_01_local
python agent.py
```

The script sends a few demo prompts to Vera (Spanish and English) and prints her designed test cases.

## What to expect

Vera reads the spec and produces structured test cases, for example:

```
Test case #1: Login with valid user [high] on 'login' page
  Steps: enter standard_user / secret_sauce, click Login
  Expected: lands on the inventory page with 6 products

Test case #2: Login with locked user [high] on 'login' page
  Steps: enter locked_out_user / secret_sauce, click Login
  Expected: error banner, login rejected

Test case #3: Login with empty password [medium] ...
```

Try your own prompts:
- `"Diseñá casos para el flujo de agregar al carrito"`
- `"What boundary cases would you test on the checkout zip code field?"`

## Files

| File | What it does |
|---|---|
| `agent.py` | The agent — grows with each level. Currently: local, designs test cases |
| `agent_tools.py` | The app spec (as data) + the `get_app_spec` tool |

## What's next

Level 02 wraps this same Vera as an HTTP service and runs it locally, so you can see the contract AgentCore Runtime expects before deploying.

➡️ [Go to Level 02](../level_02_http_contract/INSTRUCTIONS.md)

## Troubleshooting

| Error | Fix |
|---|---|
| `ModuleNotFoundError: strands` | Activate the venv (`source .venv/bin/activate`) and run `pip install -r ../requirements.txt` |
| `AccessDeniedException` on Bedrock | Check your AWS credentials. Serverless models are enabled by default; Anthropic models need a one-time use-case form on first use (Bedrock console → Model access) |
| Vera answers in the wrong language | The system prompt tells her to match your language — try prompting in Spanish or English |
