# 🛠️ Level 06: Deploy without the CLI (boto3 + Finch + ECR)

## What are we building?

The **same browsing Vera from Level 05** — she drives Chromium with Playwright, records the session and uploads it to S3 — but deployed to AgentCore Runtime **without the AgentCore CLI**. We do by hand what the CLI automated: package the **ARM64 container image** with **Finch**, push it to **ECR**, create the **IAM execution role**, and create + invoke the runtime with **boto3**.

This is the "full control" path: more steps, but you see every moving part and can drive it from your own code or CI/CD. **Same container as Level 05** — the Dockerfile even reuses Level 05's `agent.py` and `browser_tools.py` — except *you* build and register everything instead of the CLI.

> Based on the official tutorial: [Get started without the AgentCore CLI](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/getting-started-custom.html).

## Why would you do this instead of the CLI?

| | Levels 03–05 — CLI | Level 06 — boto3 + Finch + ECR |
|---|---|---|
| Effort | One command (`agentcore deploy`) | Several manual steps |
| Image build | CLI / CodeBuild does it | You build and push it yourself |
| Env vars | No `--env` flag (we baked the bucket into the Dockerfile) | `environmentVariables` in `create_agent_runtime` |
| Control | CLI/CDK decides | You control the image, role, env, and API calls |
| Best for | Fast iteration, prototyping | Custom pipelines, full control, no Node.js/CLI dependency |

The CLI is faster; this path is what you reach for when you want full control or to deploy from your own pipeline without the CLI.

## Key concepts

- **ARM64 container:** AgentCore Runtime requires `linux/arm64` images. We build with Finch.
- **ECR (Elastic Container Registry):** Where the image lives so AgentCore can pull it.
- **Execution role:** The IAM role AgentCore assumes to run Vera (Bedrock, ECR, logs, traces — and **S3** for the recordings).
- **Runtime env vars:** `create_agent_runtime` takes `environmentVariables`, so here we pass `RECORDINGS_BUCKET` directly — no Dockerfile constant needed (unlike the CLI path).
- **Control plane vs data plane:**
  - `bedrock-agentcore-control` → manage runtimes (`create_agent_runtime`)
  - `bedrock-agentcore` → use runtimes (`invoke_agent_runtime`, `stop_runtime_session`)

## Prerequisites

- Level 05 completed (you have the browsing Vera: `level_05_deploy_container/agent.py` + `browser_tools.py`, and the recordings bucket from `setup_recordings.py`)
- **A running container engine — we use [Finch](https://github.com/runfinch/finch).** Finch is AWS's free, open-source tool for building and running containers locally (the AWS alternative to Docker Desktop, which is paid for larger companies). AgentCore officially supports **Docker, Podman, or Finch** — we pick Finch to stay free and AWS-native. Install and start it:
  ```bash
  brew install --cask finch
  finch vm init     # first time only — creates AND starts the Linux VM
  finch version     # confirm it's up
  ```
  > Use `finch vm init` only once. Later, if the VM is stopped (e.g. after a reboot), start it again with `finch vm start`.
  > Finch commands mirror Docker — just swap `docker` for `finch`. If you'd rather use Docker, every `finch` command below works the same as `docker` (and AgentCore supports it too).
- AWS credentials configured (`export AWS_PROFILE=<your-profile>`)
- `boto3` installed in your venv

## Step 0: Where you are and where the files live

**File model for this level:**
- The **browsing Vera** code is reused straight from Level 05 — `level_05_deploy_container/agent.py` and `browser_tools.py`. We don't rewrite it.
- This level's own files — `agent_tools.py` (the app spec), the `Dockerfile`, `requirements.txt`, and the boto3 scripts — live in `level_06_deploy_no_cli/`.
- The Dockerfile's build context is the **repo root** (`.`), so it can copy from both folders.

Get back to the repo root (Level 03 may have left you inside `vera/`):

```bash
cd /path/to/agentcore-runtime-vera     # the repo root
ls level_05_deploy_container/agent.py level_06_deploy_no_cli/agent_tools.py    # both should exist
```

> The recordings bucket from Level 05 is reused. Make sure it exists (you ran `setup_recordings.py` in Level 05) and keep its name handy — you'll set it in a couple of scripts below.

## Step 1: Build the ARM64 image and test locally

```bash
# Build for ARM64 — context is the repo root (.), Dockerfile from this level
finch build --platform linux/arm64 \
  -f level_06_deploy_no_cli/Dockerfile \
  -t vera-agent:arm64 .

# Run locally with your AWS creds + the recordings bucket
finch run --platform linux/arm64 -p 8080:8080 \
  -e AWS_ACCESS_KEY_ID -e AWS_SECRET_ACCESS_KEY -e AWS_SESSION_TOKEN -e AWS_REGION \
  -e RECORDINGS_BUCKET=vera-recordings-<your-suffix> \
  vera-agent:arm64
```

In another terminal, confirm the contract works and Vera browses:
```bash
curl localhost:8080/ping
curl -X POST localhost:8080/invocations -H "Content-Type: application/json" \
  -d '{"prompt": "Ejecutá el test de login con el usuario standard_user"}'
```

Stop the container when done (Ctrl+C).

> First build is slow — it installs Chromium + its OS libs (same as Level 05). Later builds reuse the cached layers.

## Step 2: Push the image to ECR

```bash
REGION=$AWS_REGION
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)

# Create the repository
aws ecr create-repository --repository-name vera-agent --region $REGION

# Log in to ECR
aws ecr get-login-password --region $REGION \
  | finch login --username AWS --password-stdin $ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com

# Build + push the ARM64 image (context = repo root)
finch build --platform linux/arm64 \
  -f level_06_deploy_no_cli/Dockerfile \
  -t $ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com/vera-agent:latest .

finch push $ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com/vera-agent:latest
```

## Step 3: Create the execution role

The CLI made this automatically; here we create it with `setup_role.py`. It includes **S3 write** for the recordings bucket, so set `RECORDINGS_BUCKET` (and `REGION`) at the top of the file first, then run from the repo root:

```bash
python level_06_deploy_no_cli/setup_role.py
```

It prints the **role ARN** — copy it for the next step.

## Step 4: Deploy with boto3

Edit `deploy_agent.py` and fill in `ACCOUNT_ID` and `RECORDINGS_BUCKET`, then:

```bash
python level_06_deploy_no_cli/deploy_agent.py
```

This calls `create_agent_runtime` with your container image + role, and passes the bucket through `environmentVariables` (no Dockerfile constant needed here). It prints the **runtime ARN** — copy it.

## Step 5: Invoke with boto3

Paste the runtime ARN into `invoke_agent.py`, then:

```bash
python level_06_deploy_no_cli/invoke_agent.py
```

Same browsing Vera, now invoked programmatically through the AWS SDK. She runs the login test and returns the report + the recording link.

## Step 6: Stop the session (save costs)

Sessions auto-terminate after the idle timeout, but you can end one early:

```bash
python level_06_deploy_no_cli/stop_session.py
```

## What changed?

| | Levels 03–05 (CLI) | Level 06 (no CLI) |
|---|---|---|
| Tool | AgentCore CLI | Finch (containers) + boto3 + AWS CLI |
| Packaging | CLI builds (CodeZip / CodeBuild) | You build the ARM64 image + push to ECR |
| Env vars | baked into the Dockerfile | `environmentVariables` in `create_agent_runtime` |
| Create runtime | `agentcore deploy` | `create_agent_runtime` (boto3) |
| Invoke | `agentcore invoke` | `invoke_agent_runtime` (boto3) |

Same Vera, same browser + recording — you just did manually what the CLI orchestrates. That's the trade-off: more control, more steps.

## Files

| File | What it does |
|---|---|
| `Dockerfile` | ARM64 image — installs Chromium/Playwright and reuses Level 05's Vera |
| `requirements.txt` | Vera's deps for this image (includes `playwright`) |
| `setup_role.py` | Creates the IAM execution role (Bedrock, ECR, logs, traces, S3) |
| `deploy_agent.py` | `create_agent_runtime` via boto3 (passes the bucket as an env var) |
| `invoke_agent.py` | `invoke_agent_runtime` via boto3 |
| `stop_session.py` | `stop_runtime_session` via boto3 |

## What's next

Level 07 takes Vera fully managed — a **Harness** declared by config, driving a managed **Browser Tool + Code Interpreter**, with no code and no container.

➡️ [Go to Level 07](../level_07_managed_qa/INSTRUCTIONS.md)

## Troubleshooting

| Error | Fix |
|---|---|
| `exec format error` | Image isn't ARM64 — rebuild with `--platform linux/arm64` |
| `finch: command not found` | `brew install --cask finch`, then `finch vm init && finch vm start` |
| Build/run can't connect | Start the VM: `finch vm start` (needed after each reboot) |
| Build fails on `playwright install` | Base image must be Debian-based (the uv `bookworm` image is); `--with-deps` needs `apt-get` |
| ECR `denied` / auth error | Re-run the `aws ecr get-login-password ... \| finch login` step |
| `AccessDeniedException` creating runtime | The execution role is missing permissions — re-run `setup_role.py` |
| `AccessDenied` on the recording upload | The role lacks `s3:PutObject` for the bucket — check `RECORDINGS_BUCKET` in `setup_role.py` |
| Invoke returns 403 | The role can't pull the ECR image or invoke Bedrock — check the role policy |
| `runtimeSessionId too short` | It must be 33+ characters |
