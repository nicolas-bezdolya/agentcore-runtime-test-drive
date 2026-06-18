# ☁️ Level 03: Deploy to the Cloud

## What are we building?

We take the same Vera HTTP service from Level 02 and deploy it to **AgentCore Runtime** with the **AgentCore CLI**. The CLI scaffolds a small project, we drop Vera's code into it, and one command provisions everything in AWS.

## Key concepts

- **AgentCore Runtime:** Serverless hosting for agents. Each user session runs in an isolated microVM — AWS handles scaling, security, and session isolation.
- **AgentCore CLI (`@aws/agentcore`):** A Node.js CLI that scaffolds, deploys, and invokes agents. It's the current recommended tool for AgentCore (it replaces the older pip Starter Toolkit).
- **Project scaffolding:** `agentcore create` generates a standard project: an `agentcore/` folder (config + CDK) and an `app/<agent>/` folder with the agent code, its `pyproject.toml`, and a Python env. This structure is what `deploy` reads — it's the CLI's standard.
- **CodeZip:** Your Python code is packaged as a zip and uploaded — no Docker at this level (containers come in Level 05).
- **CDK under the hood:** The CLI provisions AWS resources through AWS CDK + CloudFormation, which needs a one-time **bootstrap** per account/region.

> **Heads up:** the AgentCore CLI is in public preview and may change. Pin a known-good version for your workshop run.

## How a deploy actually works (the flow)

When you run `agentcore deploy`, this happens in order:

1. **Reads the declarative config.** The CLI opens `agentcore/agentcore.json` — your runtime is declared there (name, `codeLocation: app/vera/`, `entrypoint: main.py`, build type, protocol). This file is the source of truth for *what* to deploy.
2. **Packages your code (CodeZip).** It takes the `app/vera/` folder (your `main.py` + `agent_tools.py` + the deps in `pyproject.toml`), installs dependencies, and builds a **zip**.
3. **Generates infrastructure with CDK.** The CLI turns `agentcore.json` into a CDK project (in `agentcore/cdk/`) and *synthesizes* it into a **CloudFormation** template describing the IAM role, the AgentCore Runtime, and the endpoint.
4. **Uploads and provisions.** CDK uploads your code zip to an S3 bucket and tells CloudFormation to create those resources in your account.
5. **Returns the ARN.** When it finishes, the runtime is live and you get its ARN to invoke.

### Why the CDK bootstrap prompt?

Step 4 needs a place to upload the zip (an **S3 bucket**) and **permissions** to create resources on your behalf. On a fresh account these don't exist yet. **CDK bootstrap** creates them once — a CloudFormation stack called `CDKToolkit` containing:
- an **S3 bucket** for deployment assets (your code zips),
- an **ECR repo** (for container images, if you use them),
- the **IAM roles** CDK assumes to deploy.

Think of it as setting up CDK's "workbench" in your account. It runs **once per account + region**; every future deploy reuses it. When the CLI shows *"CDK bootstrapping required"*, confirm with **Y/Enter** — it creates the `CDKToolkit` stack and nothing else, then the deploy continues.

> This is the main reason the new CLI feels heavier than the old Starter Toolkit: everything goes through CDK + CloudFormation (declarative, versioned, repeatable infrastructure), which trades a bit of upfront setup for production-grade deployments.

## Prerequisites

- Level 02 completed (you understand the HTTP contract — this level ships its own copy of Vera's code)
- **Node.js 20+** (the CLI is an npm package)
- AWS credentials configured (`export AWS_PROFILE=<your-profile>`)
- AWS CDK installed

## Step 1: Install the AgentCore CLI

```bash
npm install -g @aws/agentcore
agentcore --help
```

> **Conflict with the old Starter Toolkit?** Both CLIs use the `agentcore` command. If `agentcore --help` shows a "migrate to the new CLI" warning or `configure/launch` commands, the old pip toolkit is shadowing it. Remove it:
> ```bash
> pip uninstall bedrock-agentcore-starter-toolkit      # or pipx / uv tool uninstall
> ```
> Check which one wins with `which agentcore`. See the [Appendix](#appendix-the-old-way-starter-toolkit) for the old commands.

## Step 2: Create the project (with the agent)

`agentcore create` scaffolds the project **and** a starter Strands agent — code, `pyproject.toml`, and Python env — in one command. We use the **non-interactive** form by default; it's faster and scriptable.

```bash
# back to the repo root if you're still inside a level folder (e.g. from Level 02)
cd ..
agentcore create --name vera --framework strands --model-provider bedrock --memory none --skip-git
```

What the flags mean:
- The non-interactive `create` requires **all four** of `--name`, `--framework`, `--model-provider`, `--memory` together (or `--no-agent` for an empty project). Pass fewer and it errors out.
- `--skip-git` skips the automatic `git init`, so you **don't need git configured** at all.

This creates a `vera/` project with a working agent at `vera/app/vera/` — including its `main.py` **and a complete `pyproject.toml`** (it already lists `strands-agents`, `bedrock-agentcore`, and the runtime deps).

> **Build type — CodeZip (the default).** We didn't pass a `--build` flag, so `create` used **CodeZip**: your Python code is zipped and uploaded, no Docker needed. You can confirm it in `agentcore/agentcore.json` (`"build": "CodeZip"`). The alternative is a container image (your own ARM64 Docker build) — we use that in **Level 05** (with the CLI and `--build Container`), and again by hand in **Level 06**.

<details>
<summary><b>Alternative: interactive wizard</b></summary>

Run `agentcore create` with no flags to be walked through the same choices (project name, framework, model provider, memory):

```bash
agentcore create
```

Note: the wizard always runs `git init` and has **no `--skip-git`**, so you need a git identity first (local only, pushes nothing):
```bash
git config --global user.email "you@example.com"
git config --global user.name "Your Name"
```
</details>

## Step 3: Drop in Vera's code

`create` generated a template agent. We replace its code with the Vera from Levels 01–02 and add her tools. We **leave the generated `pyproject.toml` untouched** — it already declares everything Vera needs.

Run from the directory where you created the `vera/` project (so `vera/` and `level_03_deploy/` are siblings). This level ships its own clean copy of Vera (default port 8080, untouched by any local edits you made in Level 02):

```bash
cp -f level_03_deploy/agent.py        vera/app/vera/main.py
cp -f level_03_deploy/agent_tools.py  vera/app/vera/agent_tools.py
```

| File | Who owns it | Why |
|---|---|---|
| `main.py` | us (copied from `agent.py`) | Vera's code — the entrypoint the CLI expects |
| `agent_tools.py` | us | Vera's tools |
| `pyproject.toml` | **the CLI** (generated by `create`) | Dependency list — the CodeZip build's equivalent of `requirements.txt`. Don't touch it unless Vera needs a new import |

Now move **into the project folder** — every command from here on runs inside it:

```bash
cd vera
```

> Running `deploy`/`invoke` from the repo root gives *"No agentcore project found"* — the config lives in `vera/agentcore/`.

## Step 4: Deploy

First, **preview** what will be created without touching AWS:

```bash
agentcore deploy --dry-run
```

This shows the resources CDK would provision (IAM role, runtime, endpoint) so you can review before committing. When it looks right, deploy for real:

```bash
agentcore deploy
```

The CLI packages your code (CodeZip) and uses **AWS CDK + CloudFormation** to create the IAM role, the AgentCore Runtime, and the endpoint, then reports the runtime ARN.

> **First deploy only — CDK bootstrap.** The first time you deploy in an account+region, the CLI asks to run a one-time **CDK bootstrap**. It creates a `CDKToolkit` CloudFormation stack with the resources CDK needs (an S3 bucket for assets, IAM roles, an ECR repo). Confirm with **Y/Enter** — later deploys reuse it.
>
> This happens even with CodeZip: "CodeZip" only describes how *your code* is packaged; the CLI always provisions infrastructure through CDK. (The old Starter Toolkit didn't use CDK, which is why it felt simpler.)

## Step 5: Invoke Vera in the cloud

```bash
agentcore invoke "Diseñá los casos de prueba para el login del sitio"
agentcore invoke "What test cases would you cover for the checkout flow?"
```

Same Vera, same test cases as Levels 01–02 — now running on AgentCore Runtime.

> 🔒 **Public vs private:** by default the agent deploys in `PUBLIC` network mode. The CLI also supports `--network-mode VPC` (with `--subnets` and `--security-groups`) so the agent runs inside your VPC, unreachable from the public internet and able to reach private resources. We keep `PUBLIC` for the workshop.

## What changed?

| | Level 02 | Level 03 |
|---|---|---|
| Where it runs | Local (`python agent.py`) | AgentCore Runtime (cloud) |
| How you call it | `curl localhost:8080` | `agentcore invoke` |
| New steps | — | Scaffold project, drop in code, deploy via the CLI (CDK) |

## What's next

Level 04 versions Vera — ship a fast **v1** and a thorough **v2**, then promote and roll back with endpoints, all on the agent you just deployed.

➡️ [Go to Level 04](../level_04_model_versions/INSTRUCTIONS.md)

## Troubleshooting

| Error | Fix |
|---|---|
| `agentcore: command not found` | `npm install -g @aws/agentcore` (needs Node.js 20+) |
| Warning to "migrate to new CLI" / `configure` commands | Old pip Starter Toolkit is shadowing the new CLI — `pip uninstall bedrock-agentcore-starter-toolkit` |
| `create` errors: "provide all: --framework, --model-provider, --memory" | The non-interactive `create` needs all four flags together (or `--no-agent`) |
| `create` fails at "Initialize git repository" | Add `--skip-git`, or configure a git identity |
| Deploy: "Required project file not found: app/vera/pyproject.toml" | The project wasn't scaffolded with an agent — re-run the full `create` command (all four flags) |
| Deploy: "CDK bootstrapping required" | Confirm **Y** — it's a one-time per account/region setup |
| `Unable to resolve AWS credentials` | `export AWS_PROFILE=<your-profile>` in the same terminal |

---

## Appendix: the old way (Starter Toolkit)

Before the AgentCore CLI, deploys used the pip-based **Starter Toolkit**, which worked directly on a single `agent.py` (no project scaffolding):

```bash
pip install bedrock-agentcore-starter-toolkit
agentcore configure -e agent.py -n vera_qa -dt direct_code_deploy -rt PYTHON_3_13 -rf requirements.txt --non-interactive
agentcore launch
agentcore invoke '{"prompt": "..."}'
```

It's being deprecated in favor of the `@aws/agentcore` CLI used above — shown here only for reference. Note the old toolkit didn't use CDK, so it had no bootstrap step.
