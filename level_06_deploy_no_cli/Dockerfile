# AgentCore requires ARM64. Use uv's ARM64 Python base image.
FROM --platform=linux/arm64 ghcr.io/astral-sh/uv:python3.13-bookworm-slim

WORKDIR /app

# This level's deps include Playwright (Vera browses, exactly like Level 05)
COPY level_06_deploy_no_cli/requirements.txt ./
RUN uv pip install --system -r requirements.txt

# Chromium + its OS libraries — the same browser capability we built in Level 05
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
RUN playwright install --with-deps chromium && chmod -R 755 /ms-playwright

# The SAME browsing Vera from Level 05 (reused, not rewritten).
# Context is the repo root, so we copy straight from the Level 05 folder.
COPY level_05_deploy_container/agent.py         ./agent.py
COPY level_05_deploy_container/browser_tools.py ./browser_tools.py
COPY level_06_deploy_no_cli/agent_tools.py      ./agent_tools.py

# AgentCore Runtime contract: serve on 0.0.0.0:8080 with /invocations + /ping
EXPOSE 8080

# BedrockAgentCoreApp.run() serves the contract for us
CMD ["python", "agent.py"]
