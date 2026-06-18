# 🔍 AgentCore Runtime Test Drive

> Build a QA agent from scratch and learn **Amazon Bedrock AgentCore Runtime** one deploy at a time. 🚀

---

## 📖 What is this?

A progressive, hands-on workshop to master **Amazon Bedrock AgentCore Runtime** — the serverless hosting environment for AI agents — through a single, realistic use case: a QA agent called **Vera** that tests web applications.

Unlike a tour of every AgentCore service, this workshop stays laser-focused on **Runtime**: how you package, deploy, version, and operate an agent in production. Vera doesn't change *what* she is — she changes *how she runs*. Each level is a different way to deploy or operate the same agent, from raw HTTP contract to fully managed.

The app under test is the well-known **[saucedemo.com](https://www.saucedemo.com)** — a demo e-commerce site used across the QA community.

Each level folder (`level_XX_name/`) contains:
- `INSTRUCTIONS.md` — Step-by-step guide to complete the level
- `agent.py` — The agent code for that level (where applicable)
- `setup_*.py` — Setup scripts for AWS resources (when needed)

---

## 🏗️ Levels

| # | Level | Runtime concept | What Vera does |
|---|-------|-----------------|----------------|
| 01 | **Local** | Plain agent — no HTTP yet | Designs test cases from a spec, runs as a script on your laptop |
| 02 | **HTTP Contract** | The service contract (`/invocations`, `/ping`) run locally | Same Vera, wrapped as an HTTP service on port 8080 |
| 03 | **Deploy (CLI · CodeZip)** | Deploy with the AgentCore CLI, code-zip packaging | Same Vera in the cloud — the easy path |
| 04 | **Model Versions** | Versions + endpoints (blue-green / rollback) | Vera v1 (fast/cheap Haiku) vs v2 (thorough Sonnet) — promote and roll back instantly |
| 05 | **Container (CLI) · Vera browses** | Same CLI with `--build Container`; install Chromium/Playwright in the image | Vera *executes* a login test in a real browser, records it and uploads to S3 |
| 06 | **Deploy without the CLI** | boto3 + Finch + ECR + `create_agent_runtime` by hand | Same browsing Vera as Level 05, deployed manually — the full-control path |
| 07 | **Managed QA Harness** | Harness (Preview) — a managed agent declared by **config** (model + prompt + tools); AgentCore runs the loop, no framework code, no container | Declare Vera with a managed **Browser Tool** (session recorded to S3) + **Code Interpreter** (builds a chart uploaded to S3) and run a QA suite — from the CLI **and** the Console; recording + downloadable chart, nothing coded or operated |

**Scope:** This workshop covers **AgentCore Runtime**, the **Browser Tool** and **Code Interpreter** built-in tools, and the managed **Harness** (Preview). Other AgentCore primitives (Memory, Identity, Gateway, Observability) are covered in their own sessions.

---

## 🧰 What this workshop uses

| Tool | What it's for |
|---|---|
| **Python 3.10+** | Runs the agent locally and is the runtime version we deploy to the cloud |
| **Strands Agents SDK** (`strands-agents`, `strands-agents-tools`) | The framework we use to build Vera (agent loop, tools, model integration) |
| **bedrock-agentcore** | The SDK that wraps Vera as an HTTP service (`/invocations`, `/ping`) for the Runtime |
| **AgentCore CLI** (`@aws/agentcore`, npm — needs Node.js 20+) | Creates, deploys, and invokes the agent on AgentCore Runtime (Level 03+). Replaces the older pip Starter Toolkit |
| **AWS CLI + CDK** | Credentials/profile config and the deployment backend the CLI uses (Level 03+) |
| **Amazon Bedrock** | Hosts the foundation model that powers Vera. We use Anthropic Claude — Haiku for most levels, Sonnet for Level 04 |
| **Finch** (or Docker / Podman) | Builds and runs the ARM64 container image locally (Level 05+). Finch is AWS's free, open-source container tool |

---

## ⚙️ Prerequisites

- **Python 3.10 or newer**
- **Node.js 20+** (only from Level 03 onward — the AgentCore CLI is an npm package)
- AWS account with Amazon Bedrock access (needed from Level 03 onward)
- AWS CLI installed (needed from Level 03 onward)

> **Windows note:** the container levels (L05/L06) need a container engine — **Finch** or **Docker Desktop** — which runs on **WSL2**. Install it once with `wsl --install`. Everything else (CLI, CodeZip deploys, local levels) works on Windows natively.

### Step 0: Install Python (skip if you already have 3.10+)

Check first with `python3 --version`. If you need to install it:

**macOS** (with Homebrew):
```bash
# Install Homebrew first if you don't have it:
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
brew install python
```

**Ubuntu / Debian:**
```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip
```

**Windows** (PowerShell, with winget):
```powershell
winget install Python.Python.3.13
py --version
```
Or download the installer from [python.org/downloads](https://www.python.org/downloads/) and check **"Add python.exe to PATH"**.

### Step 0b: Install Node.js + npm (only needed from Level 03 onward)

The AgentCore CLI is an npm package, so you need **Node.js 20+** (npm ships with Node). Check with `node --version`. To install:

**macOS** (Homebrew):
```bash
brew install node
```

**Ubuntu / Debian** (NodeSource, for v20+):
```bash
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install nodejs
```

**Windows** (PowerShell, with winget):
```powershell
winget install OpenJS.NodeJS.LTS
node --version
```

> If a later `npm install -g` fails with `EACCES` (permission denied on a global path like `/usr/lib/node_modules`), prefix it with `sudo` (macOS/Linux) — e.g. `sudo npm install -g @aws/agentcore`.

### Step 1: Create and activate a virtual environment

We work inside a `venv` so dependencies stay isolated. You create it **once** at the repo root, and **activate it in every terminal session** you use for this workshop.

```bash
# Create the venv (ONCE) — replace 3.xx with your Python version, e.g. 3.13
python3.xx -m venv .venv        # macOS / Linux
# py -m venv .venv              # Windows (PowerShell) — uses the py launcher

# Activate it (every new terminal)
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\activate         # Windows (PowerShell)
```

When active, your prompt shows `(.venv)`. From now on `python` and `pip` point to your venv's interpreter — so **every other command in the workshop just uses `python`** (no version suffix, ever again). You only type the version once, here, to create the venv.

### Step 2: Install dependencies (inside the venv)

```bash
pip install -r requirements.txt
```

### Step 3: Configure AWS credentials (from Level 02 onward)

Configure a named profile:
```bash
aws configure --profile <your-profile>
```

Or with temporary credentials (workshop, SSO, etc.):
```bash
aws configure set aws_access_key_id <your-key> --profile <your-profile>
aws configure set aws_secret_access_key <your-secret> --profile <your-profile>
aws configure set aws_session_token <your-token> --profile <your-profile>
aws configure set region <your-region> --profile <your-profile>
```

Then, in each terminal (after activating the venv):
```bash
export AWS_PROFILE=<your-profile>
```

Verify it's configured (prints your account, user/role ARN):
```bash
aws sts get-caller-identity
```

---

## ⚡ Get Started

Head to [Level 01](level_01_local/INSTRUCTIONS.md) and follow the instructions. No AWS account needed for the first level.

---

## 👤 Author

Nicolás Bezdolya

---

> _"Every happy path hides an edge case."_ 🔍
