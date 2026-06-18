# 📦 Level 05: Container with the CLI — Vera Browses (and records)

## What are we building?

Until now Vera only *designed* test cases. In this level she actually **executes** a login test by **driving a real Chromium browser with Playwright** on saucedemo.com, **records a video** of the session, **uploads it to S3** and hands you back a **download link**.

That browser capability is exactly why we move from CodeZip to a **container**: Playwright and Chromium are system-level dependencies that a code zip can't install.

We still use the **AgentCore CLI** — just with `--build Container`. The CLI generates a Dockerfile, builds the image in CodeBuild, and deploys it.

> We do the browser ourselves here: install Chromium/Playwright in the image, record the session, and write the S3 upload + presigned-link plumbing by hand. It's a fair amount of moving parts — keep an eye on how much setup it takes.

### What are Playwright and Chromium (and why both)?

- **Chromium** is the open-source browser engine behind Chrome. It's the actual browser that opens the page, renders saucedemo, and runs its JavaScript — the same thing a human tester would click in.
- **Playwright** is a Python library that **drives** that browser programmatically: go to a URL, type into a field, click a button, check the result, record a video. It's the "hands" operating Chromium.

So Vera uses **Playwright (the code that controls)** + **Chromium (the browser being controlled)**. We need a real browser because the test isn't just an HTTP call — it exercises the actual login UI (fields, buttons, redirects) exactly as a user would, which is the whole point of a functional/UI test.

## Why a container instead of CodeZip?

CodeZip only packages Python code + pip deps. Vera now needs **Chromium + its OS libraries** — installed with `playwright install --with-deps chromium`, which runs `apt-get` under the hood. That's system-level, so CodeZip can't do it. A **container** can: you control the whole image. This is the real, concrete reason to choose `--build Container`.

## Key concepts

- **`--build Container`:** `agentcore create` scaffolds a **Dockerfile** in the agent folder instead of zipping code.
- **Remote build via CodeBuild:** `agentcore deploy` builds the ARM64 image **in AWS CodeBuild** and pushes it to ECR — no local Docker engine needed to deploy.
- **`agentcore dev`:** the CLI's local dev server / chat UI — handy to test before deploying (this one *does* need a local container engine).
- **Playwright:** a Python browser-automation library — the "hands" that drive the browser (navigate, fill, click, record).
- **Chromium:** the open-source browser engine (the one behind Chrome) that Playwright actually opens and operates.
- **Recording → S3:** the container filesystem is ephemeral, so Vera uploads the `.webm` to an S3 bucket with boto3 and returns a **presigned URL** (a temporary link, valid 1h) to download it.

## Prerequisites

- Level 03 completed (you know the CLI `create → deploy → invoke` flow)
- AgentCore CLI installed, AWS credentials configured, CDK bootstrapped (from Level 03)
- For `deploy`: no local Docker engine needed (built remotely in CodeBuild)
- For the optional `agentcore dev` step: a local container engine (we set up Finch in Level 06)

## Step 1: Create the recordings bucket

Pick a globally-unique bucket name and **export it once** — this same variable feeds the bucket creation, the Dockerfile, and the IAM step later, so you only type it here:

```bash
# into this level's folder (you were in the vera/ project from Levels 03-04)
cd ../level_05_deploy_container
export RECORDINGS_BUCKET=vera-recordings-<something-unique>
# reads $RECORDINGS_BUCKET and creates the bucket
python setup_recordings.py
```

> Keep this terminal (and the `export`) for the rest of the level — Steps 4 and 7 reuse `$RECORDINGS_BUCKET`.

## Step 2: Create a container-build project

The CLI creates the project in your **current** folder, and the copy commands below assume you're at the **repo root** — so go back there first:

```bash
cd ..    # from level_05_deploy_container back to the repo root
agentcore create --name veracontainer --framework strands --model-provider bedrock --memory none --build Container --skip-git
```

This generates `veracontainer/` with an agent at `veracontainer/app/veracontainer/` that includes a **`Dockerfile`**, **`.dockerignore`**, `pyproject.toml`, and `main.py`.

> Same flags as Level 03 — the only new one is `--build Container`.

## Step 3: Drop in the browsing Vera

This level's Vera adds a browser tool, so we copy three files into the agent folder (run from the repo root):

```bash
cp -f level_05_deploy_container/agent.py         veracontainer/app/veracontainer/main.py
cp -f level_05_deploy_container/browser_tools.py veracontainer/app/veracontainer/browser_tools.py
cp -f level_05_deploy_container/agent_tools.py   veracontainer/app/veracontainer/agent_tools.py
```

- `main.py` — Vera that designs **and** executes login tests
- `browser_tools.py` — the Playwright tool (`run_login_test`) that records and uploads to S3
- `agent_tools.py` — the app spec (`get_app_spec`)

## Step 4: Understand and edit the Dockerfile

Open `veracontainer/app/veracontainer/Dockerfile`. The CLI generated it for you — the important lines:

```dockerfile
FROM public.ecr.aws/docker/library/python:3.12-slim-trixie   # Python base
RUN pip install --no-cache-dir uv                              # uv = fast installer
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project             # install deps (cached layer)
RUN useradd ... bedrock_agentcore                              # a non-root user
COPY --chown=... . .                                           # copy the agent code in
RUN uv sync --frozen --no-dev                                  # install the project itself
USER bedrock_agentcore                                         # drop to non-root for runtime
EXPOSE 8080 8000 9000                                          # AgentCore contract ports
CMD ["opentelemetry-instrument", "python", "-m", "main"]       # start the agent
```

Make **two edits** — add only these **two new lines** right after the second `RUN uv sync --frozen --no-dev` and before `USER bedrock_agentcore` (they need root for `apt-get`, and Playwright must already be installed):

```dockerfile
# Chromium + its OS libraries (the reason we use a container)
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
RUN playwright install --with-deps chromium && chmod -R 755 /ms-playwright
# Which bucket Vera uploads recordings to (deploy has no --env flag)
ENV RECORDINGS_BUCKET=vera-recordings-<your-suffix>
```

> ⚠️ **The bucket name:** leave the `ENV RECORDINGS_BUCKET=...` line with the placeholder for now — you'll fill it from `$RECORDINGS_BUCKET` with one command below, so you don't retype it.

So that part of the file ends up looking like:

```dockerfile
RUN uv sync --frozen --no-dev          # ← already there

ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright                          # ← add
RUN playwright install --with-deps chromium && chmod -R 755 /ms-playwright  # ← add
ENV RECORDINGS_BUCKET=vera-recordings-<your-suffix>                 # ← add (filled in below)

USER bedrock_agentcore                 # ← already there
```

Now write the real bucket name into the Dockerfile from the variable you exported in Step 1:

```bash
sed -i.bak "s|RECORDINGS_BUCKET=.*|RECORDINGS_BUCKET=$RECORDINGS_BUCKET|" \
  veracontainer/app/veracontainer/Dockerfile
```

> This replaces the placeholder with `$RECORDINGS_BUCKET` so the value lives in **one** place. (`sed -i.bak` works on macOS and Linux; it leaves a `.bak` you can delete.)

> `--with-deps` pulls in the OS packages (`apt-get`) Chromium requires — the system-level step CodeZip can't do. It must run as **root**, so keep it above the `USER` line.
> `PLAYWRIGHT_BROWSERS_PATH=/ms-playwright` matters too: the install runs as root, but the agent runs as the non-root `bedrock_agentcore` user. Installing to a shared path (and `chmod 755`) lets the runtime user find Chromium — otherwise it lands in root's home and the agent reports "browser not found".
> `browser_tools.py` reads the bucket with `os.environ.get("RECORDINGS_BUCKET", ...)`, so the `ENV` constant is all you need — no code change.

Also add `playwright` to the dependencies in `veracontainer/app/veracontainer/pyproject.toml`:

```toml
dependencies = [
    # ...the lines the CLI generated...
    "playwright",
]
```

Then move into the project and **regenerate the lock file**:

```bash
cd veracontainer
uv lock --directory app/veracontainer
```

> `uv.lock` is the exact list of every package + version that gets installed. The Dockerfile installs with `uv sync --frozen`, which refuses to run if the lock doesn't match `pyproject.toml`. Since we just added `playwright`, `uv lock` updates the lock so they match — otherwise the build fails.

## Step 5 (optional): Test locally with `agentcore dev`

If you have a local container engine running (Finch/Docker — see Level 06 to set up Finch):

```bash
agentcore dev
```

Opens the **agent inspector (Chat UI) at `http://localhost:8081`**. Paste a prompt to watch Vera run the test:

```text
Ejecutá el test de login con el usuario standard_user
```

> No local engine? Skip this — `deploy` builds remotely anyway.

## Step 6: Deploy (CodeBuild builds the image)

```bash
agentcore deploy
```

The CLI builds the **container image in AWS CodeBuild** (including the Chromium install), pushes it to ECR, and provisions the runtime via CDK — no local Docker build needed. Preview first with `agentcore deploy --dry-run`.

> **Why does the deploy create Lambda functions and log groups?** Those aren't Vera — they're **helpers CDK uses behind the scenes**. CDK relies on small Lambda functions ("custom resources") to do setup steps plain CloudFormation can't, like registering the AgentCore runtime and setting log retention. The log groups are where your agent and those helpers write logs. They're created once and you don't maintain them — just the machinery the CLI uses to wire everything up.

## Step 7: Let the runtime write to S3

> **Why did the upload work in `agentcore dev` but I still need this?** In `dev` the container runs **on your machine with your AWS credentials**, so boto3 uploaded to S3 as *you*. Once deployed, Vera no longer uses your creds — she runs under the **AgentCore execution role**, which can't touch S3 by default. So this step is needed **only for the deployed runtime**.

Vera's container runs under an **execution role the CLI created** — and that role can't touch S3 yet. Find the role name and grant it write access to your bucket:

```bash
# Pull the runtime ID straight out of `agentcore status` (the bit after runtime/)
RUNTIME_ID=$(agentcore status | grep -oE 'runtime/[^ )]+' | head -1 | sed 's#runtime/##')

# Look up the execution role and strip it down to just the role name (after role/)
ROLE_NAME=$(aws bedrock-agentcore-control get-agent-runtime \
  --agent-runtime-id "$RUNTIME_ID" --region "$AWS_REGION" \
  --query roleArn --output text | sed 's#.*role/##')

# Grant that role write access to your bucket (uses the values above)
aws iam put-role-policy --role-name "$ROLE_NAME" \
  --policy-name vera-recordings-write \
  --policy-document "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",\"Action\":[\"s3:PutObject\",\"s3:GetObject\"],\"Resource\":\"arn:aws:s3:::$RECORDINGS_BUCKET/*\"}]}"
```

> Everything is automatic: `RUNTIME_ID` comes from `agentcore status`, `ROLE_NAME` from the role lookup, and the bucket from `$RECORDINGS_BUCKET` (Step 1). Just make sure `$AWS_REGION` and `$RECORDINGS_BUCKET` are set in this terminal.

Verify the policy landed on the role:

```bash
aws iam get-role-policy --role-name "$ROLE_NAME" --policy-name vera-recordings-write
```

You should see the JSON with `s3:PutObject`/`s3:GetObject` and your bucket ARN.

## Step 8: Invoke — watch Vera run a real test and grab the recording

```bash
# Happy path: standard_user should log in
agentcore invoke "Ejecutá el test de login con el usuario standard_user"

# Edge case: locked_out_user should be blocked
agentcore invoke "Ejecutá el test de login con el usuario locked_out_user"
```

Vera drives Chromium on saucedemo, performs the login, reports the steps + whether it passed or was blocked, and returns a **download link to the recorded video** — all from inside the container you just deployed.

> 🔗 **The link looks cut off in the terminal?** `agentcore invoke` masks the credential token in its on-screen output, which also chops the link's signature — so the URL printed in the terminal won't open. The **full, working link is in the invoke log**. Pull it out with:
> ```bash
> grep -ao 'https://[^ "]*X-Amz-Signature=[0-9a-f]*' \
>   "$(ls -t agentcore/.cli/logs/invoke/*.log | head -1)" | tail -1
> ```
> That prints the complete, clickable URL (valid 1h). The recording itself was uploaded fine; it's only the terminal *display* that's redacted.

> ✏️ **Edited Vera's code after deploying?** The deploy uses the copies under `veracontainer/app/veracontainer/`, not the level folder. Re-copy and redeploy:
> ```bash
> cp -f level_05_deploy_container/agent.py         veracontainer/app/veracontainer/main.py
> cp -f level_05_deploy_container/browser_tools.py veracontainer/app/veracontainer/browser_tools.py
> cd veracontainer && agentcore deploy
> ```

## What changed?

| | Level 03 (CodeZip) | Level 05 (Container) |
|---|---|---|
| Packaging | code zip | Docker image (built in CodeBuild) |
| System deps | pip only | Chromium + OS libs via Playwright |
| What Vera does | designs test cases | **designs, executes AND records** login tests in a real browser |
| Evidence | text only | video uploaded to S3 + download link |
| Build flag | default | `--build Container` |

## What's next

Level 06 deploys this same container **without the CLI** — building and pushing the image and calling the API by hand with Finch + boto3.

➡️ [Go to Level 06](../level_06_deploy_no_cli/INSTRUCTIONS.md)

## Troubleshooting

| Error | Fix |
|---|---|
| Deploy build fails on `playwright install` | Confirm the base image is Debian-based (the CLI's default is); `--with-deps` needs `apt-get` |
| Vera's test errors with "browser not found" | The `playwright install --with-deps chromium` line is missing from the Dockerfile |
| `AccessDenied` on upload | The execution role lacks `s3:PutObject` — redo Step 7 with the right role/bucket |
| Recording link gives `AccessDenied` / "requires Signature, Expires..." | The link printed in the terminal is **display-redacted** by `agentcore invoke` (token masked, signature chopped). Get the full link from the log — see the 🔗 note in Step 8 |
| Recording link 404s / `NoSuchBucket` | `RECORDINGS_BUCKET` in the Dockerfile doesn't match the bucket you created in Step 1 |
| `No container runtime found` (on `agentcore dev`) | Start Finch (`finch vm start`) or Docker — not needed for `deploy` |
| Login test always "blocked" | saucedemo expects `standard_user` / `secret_sauce`; check the username you passed |
