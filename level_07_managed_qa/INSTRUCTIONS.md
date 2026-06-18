# 🎛️ Level 07: Managed QA Harness (Preview)

## What are we building?

The capstone — and there's **no agent code at all**. Up to Level 06, Vera was a Strands agent you wrote, packaged, and deployed (CodeZip or container). Here we declare her as an **AgentCore Harness**: a **managed agent defined by configuration** — model + system prompt + tools — where **AgentCore runs the agent loop for you**. No framework, no `main.py`, no orchestration code, no container, no Playwright in your package.

And she gets superpowers from two **managed built-in tools** you create in this level:

- **Browser Tool** — a managed cloud Chrome that Vera drives in **natural language** (she decides the steps, no hard-coded selectors). A custom **recording** browser streams the session to S3.
- **Code Interpreter** — an isolated Python sandbox where Vera crunches the results and renders a chart. A custom **S3-enabled** one uploads the chart so she can hand you a download link.

So the harness records the browser session, runs the suite, builds the chart, uploads it, and returns a presigned link — **all declared, nothing coded or operated by you**.

This mirrors the official [Managed Harness sample](https://github.com/aws-samples/sample-AgentCore-Managed-Harness-News): a harness is just two config files (`harness.json` + `system-prompt.md`) registered in `agentcore.json`.

> Harness is **Preview** — it lives in the CLI's preview channel (see prerequisites).

## Key concepts

- **Harness vs runtime:** a **runtime** (Levels 03–06) hosts *your* code. A **harness** has **no code** — you declare the agent and AgentCore runs the loop. Your `agentcore.json` has a `harnesses` array; `create` fills it in.
- **Two config files:** `app/<name>/harness.json` (model, tools, limits) and `app/<name>/system-prompt.md` (the instructions). That's the whole agent.
- **Managed built-in tools:** Browser and Code Interpreter run in their own **isolated microVMs**. You create custom ones (recording browser + S3 Code Interpreter) and point the harness at them **by ARN**.
- **Recording + S3 are configuration, not code:** the recording browser is created once with `recording: {enabled: true, ...}`; the Code Interpreter's S3 upload runs under **its own execution role**. The harness writes zero plumbing — compare Level 05, where you wrote the Playwright recording + `upload_file` + presigned URL by hand.
- **No container, ever:** the heavy dependency (the browser) is a managed remote service and the loop is managed too — so there's nothing to package. Contrast Levels 05/06, where a *local* browser forced a whole container.

## Prerequisites

- The AgentCore CLI on the **preview channel** — harness isn't in stable `latest`, it's in `preview` (1.0.0-preview.x). **Only this level needs preview; Levels 01–06 use the stable CLI.**
  ```bash
  npm install -g @aws/agentcore@preview
  agentcore --version   # 1.0.0-preview.x
  ```
- The **recordings bucket from Level 05** (we reuse it). Set it once and keep it for the whole level:
  ```bash
  export AWS_REGION=<your-region>
  export RECORDINGS_BUCKET=vera-recordings-<your-suffix>
  ```
- AWS credentials, a Claude model enabled in Bedrock (the config uses Haiku 4.5)

## Step 1: Create the recording browser

The DEFAULT browser gives a live view but doesn't record. Create a **custom** browser with recording to S3 — **one config flag**, no recording code (compare Level 05's by-hand plumbing):

```bash
python level_07_managed_qa/setup_browser.py
```

It creates the browser's recording role + the custom browser and prints an identifier. Save it:

```bash
export BROWSER_IDENTIFIER=<the-id-it-printed>
```

## Step 2: Create the report Code Interpreter

The DEFAULT Code Interpreter sandbox has **no network** — great for analysis, but it can't push a file out. Create a **custom** one with S3 access so Vera can upload a downloadable chart (same move: one role + a flag):

```bash
python level_07_managed_qa/setup_report.py
```

It creates the Code Interpreter's S3 role + a custom Code Interpreter (PUBLIC network) and prints an identifier. Save it:

```bash
export REPORT_CI_IDENTIFIER=<the-id-it-printed>
```

> The **S3 upload runs under this Code Interpreter's own role** — that's why the harness role (Step 5) doesn't need S3.

## Step 3: Create the harness project

No framework, just a model provider (that's what makes it a harness, not a coded agent):

```bash
agentcore create --name veraharness --model-provider bedrock --skip-git
```

> No `--framework` — the contrast with the coded levels. In the preview CLI this scaffolds a **harness** project (`app/veraharness/harness.json` + `system-prompt.md`), already registered in `agentcore.json`. (`--skip-git` avoids the git-identity init error.)

> **Heads up (Preview quirk):** `create` scaffolds a default Memory resource into `agentcore.json` even with `--memory none`. This workshop doesn't use Memory — empty it before deploying: set the `memories` array in `veraharness/agentcore/agentcore.json` to `[]`.

## Step 4: Configure Vera — wire the tools and the bucket

Overwrite the scaffolded config with this level's two files:

```bash
cp -f level_07_managed_qa/harness.json     veraharness/app/veraharness/harness.json
cp -f level_07_managed_qa/system-prompt.md veraharness/app/veraharness/system-prompt.md
```

Now fill in the two tool ARNs and the bucket **automatically** — no hand-copying. The first block looks up the ARNs of the resources you just created (by name) and writes them into `harness.json`; the second writes your bucket into `system-prompt.md`:

```bash
HJSON=veraharness/app/veraharness/harness.json
BROWSER_ARN=$(aws bedrock-agentcore-control list-browsers --region "$AWS_REGION" \
  --query "browserSummaries[?contains(browserArn,'VeraRecordingBrowser')].browserArn | [0]" --output text)
CI_ARN=$(aws bedrock-agentcore-control list-code-interpreters --region "$AWS_REGION" \
  --query "codeInterpreterSummaries[?contains(codeInterpreterArn,'VeraReportInterpreter')].codeInterpreterArn | [0]" --output text)

sed -i.bak \
  -e "s|<RECORDING_BROWSER_ARN>|$BROWSER_ARN|" \
  -e "s|<REPORT_CODE_INTERPRETER_ARN>|$CI_ARN|" \
  "$HJSON"
grep -E "browserArn|codeInterpreterArn" "$HJSON"
```

```bash
SPROMPT=veraharness/app/veraharness/system-prompt.md
sed -i.bak -e "s|<RECORDINGS_BUCKET>|$RECORDINGS_BUCKET|g" -e "s|<AWS_REGION>|$AWS_REGION|g" "$SPROMPT"
grep -nE "$RECORDINGS_BUCKET|--region" "$SPROMPT"
```

> The browser ARN is the **recording** browser (records the session to S3); the Code Interpreter ARN is the **S3-enabled** one (renders the chart and uploads it). The `<RECORDINGS_BUCKET>` in the prompt is the bucket Vera runs `aws s3 cp` / `aws s3 presign` against — if you skip it, Vera won't know where to upload and the chart step fails. The `<AWS_REGION>` matters too: the sandbox AWS CLI defaults to `us-east-1`, so the presigned link must be signed with `--region` or it fails with "region is wrong". `create` already registered the harness — no `agentcore.json` tool editing needed.

## Step 5: Deploy

```bash
cd veraharness
agentcore deploy
```

Provisions the harness + its execution role via CDK — **no image, no zip**, there's no code.

## Step 6: Let the harness use the custom tools

The execution role `agentcore deploy` created can invoke the model, but it needs permission to **start** the Browser + Code Interpreter sessions. The stack has several roles, so we filter to the **execution** role, then attach the "use the tools" policy inline (region + account filled in automatically). The **S3 upload itself runs under the Code Interpreter's own role from Step 2** — so the harness role only needs to start sessions:

```bash
ROLE=$(aws cloudformation describe-stack-resources --stack-name AgentCore-veraharness-default --region "$AWS_REGION" \
  --query "StackResources[?ResourceType=='AWS::IAM::Role' && contains(LogicalResourceId,'ExecutionRole')].PhysicalResourceId | [0]" --output text)
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
echo "Role: $ROLE"

aws iam put-role-policy --role-name "$ROLE" --policy-name vera-harness-tools \
  --policy-document "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Sid\":\"BrowserTool\",\"Effect\":\"Allow\",\"Action\":[\"bedrock-agentcore:StartBrowserSession\",\"bedrock-agentcore:GetBrowserSession\",\"bedrock-agentcore:StopBrowserSession\",\"bedrock-agentcore:ListBrowserSessions\",\"bedrock-agentcore:ConnectBrowserAutomationStream\",\"bedrock-agentcore:ConnectBrowserLiveViewStream\",\"bedrock-agentcore:UpdateBrowserStream\"],\"Resource\":[\"arn:aws:bedrock-agentcore:$AWS_REGION:$ACCOUNT_ID:browser-custom/*\",\"arn:aws:bedrock-agentcore:$AWS_REGION:$ACCOUNT_ID:browser/*\"]},{\"Sid\":\"CodeInterpreter\",\"Effect\":\"Allow\",\"Action\":[\"bedrock-agentcore:StartCodeInterpreterSession\",\"bedrock-agentcore:InvokeCodeInterpreter\",\"bedrock-agentcore:StopCodeInterpreterSession\",\"bedrock-agentcore:GetCodeInterpreterSession\",\"bedrock-agentcore:ListCodeInterpreterSessions\"],\"Resource\":[\"arn:aws:bedrock-agentcore:$AWS_REGION:$ACCOUNT_ID:code-interpreter-custom/*\",\"arn:aws:bedrock-agentcore:$AWS_REGION:$ACCOUNT_ID:code-interpreter/*\"]},{\"Sid\":\"BedrockModel\",\"Effect\":\"Allow\",\"Action\":[\"bedrock:InvokeModel\",\"bedrock:InvokeModelWithResponseStream\"],\"Resource\":\"*\"}]}"
```

## Step 7: Run a suite — from the CLI

```bash
agentcore invoke --harness veraharness "Corré la suite de saucedemo: standard_user (debe entrar al inventario), locked_out_user (debe ser bloqueado) y problem_user (debe entrar). Consolidá y pasame el link del reporte."
```

Vera runs every case on the **recording** browser, consolidates with the Code Interpreter, uploads the chart, and ends with the **presigned link**.

More suites to try:

```bash
# End-to-end purchase flow (browser drives the whole journey)
agentcore invoke --harness veraharness "Con standard_user entrá a saucedemo, agregá 3 productos al carrito, andá al carrito, hacé checkout (completá nombre, apellido y código postal) y verificá que llega a la pantalla de 'Thank you for your order'. Resumí cada paso y si pasó o falló."
```

```bash
# Code Interpreter only — analytics + downloadable chart (no browser)
agentcore invoke --harness veraharness "Usá solo el code interpreter. Generá con numpy 90 días de tiempo de respuesta de una API con un pico entre el día 40 y 50, y armá un dashboard con serie temporal, histograma y media móvil de 7 días. Subilo a S3 y pasame el link."
```

- **Watch it live / replay:** Console → **Built-in tools** → Browser → your `VeraRecordingBrowser` → **View live session** (live) or **View recording** (after).
- **Persist a session:** `agentcore invoke --harness veraharness --session-id "<33+ chars>" "..."`.

> Plain `agentcore invoke` looks for a coded *agent* and fails with "No agents defined" — a harness has none, so always pass `--harness veraharness`.

## Step 8: Run a suite — from the AWS Console

The same harness is invokable from the console, no terminal:

1. AWS Console → **Amazon Bedrock AgentCore** → **Harness** → select **`veraharness`**.
2. Open its **invoke / test** panel and send the suite as a message.
3. While it runs, open **Built-in tools → Browser → View live session** to watch Vera click through each case.

## What changed?

| | Levels 05/06 (self-managed) | Level 07 (harness) |
|---|---|---|
| The agent | Strands code you wrote + packaged | **two config files** — no code |
| Browser | install Chromium + Playwright in a **container** | **managed** cloud browser, by ARN |
| Navigation | hard-coded Playwright selectors | **natural language** — Vera decides the steps |
| The loop | your framework runs it | **AgentCore runs the loop** |
| Recording | record + upload to S3 + presign **by hand** | **config flag** on the custom browser — AWS records + uploads |
| Analysis / chart | — | managed **Code Interpreter** renders + uploads the chart |
| Deploy | container + ECR (or CodeZip) | `agentcore deploy` of **config** — no image, no zip |
| Infra you own | container, image, S3 wiring | a bucket (reused) — that's it |

## What's next

That's the workshop. You took QA from a local script all the way to a **managed agent declared by configuration**: the HTTP contract, CLI and manual deploys, model versions with blue-green/rollback, a real browser in a container — and finally a harness where the platform runs the loop, drives a managed browser in natural language, records to S3, and produces a downloadable chart, with **no code, no container, and nothing for you to operate**.

🔍 _"Every happy path hides an edge case."_

## Troubleshooting

| Error | Fix |
|---|---|
| `agentcore invoke` → "No agents defined" | A harness isn't an agent — pass `--harness veraharness` |
| `agentcore status` → "Local only" | The harness was registered but not deployed — re-run `agentcore deploy` (and make sure the project was created by the **preview** CLI, which generates the harness CDK) |
| `put-role-policy` → "roleName is invalid" | `$ROLE` matched more than one role — the Step 6 query filters to `ExecutionRole`; confirm `echo "$ROLE"` shows a single name |
| `AccessDeniedException` on `Start*Session` | The harness execution role is missing the tool policy — re-run Step 6 |
| Vera invents PASS / never opens the browser | The harness role can't start the browser (redo Step 6), or the browser ARN in `harness.json` is wrong (re-run the Step 4 ARN block) |
| Chart upload denied / Vera guesses the bucket | The `<RECORDINGS_BUCKET>` placeholder in `system-prompt.md` wasn't replaced (re-run the Step 4 prompt `sed`), or the Code Interpreter ARN isn't the **S3-enabled** one |
| Report link fails with `AuthorizationQueryParametersError` / "region is wrong" | The `aws s3 presign` was signed for `us-east-1` — the `<AWS_REGION>` placeholder wasn't filled (re-run the Step 4 prompt `sed`, which adds `--region` to the cp/presign lines) |
| Vera stops after the first case | Make the suite explicit ("probá los tres: standard_user, locked_out_user Y problem_user") |
| `runtimeSessionId too short` | Use a 33+ char `--session-id` |
| Model access error | Enable the model in **Bedrock → Model access**, in the region you deployed to |
