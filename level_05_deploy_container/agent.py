"""
AgentCore Runtime: Vera — Level 04: Container 📦
Same Vera, but now she can EXECUTE tests by driving a real browser (Playwright).
That browser capability is why we package her as a container.
"""

from strands import Agent
from strands.models import BedrockModel
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from agent_tools import get_app_spec
from browser_tools import run_login_test

SYSTEM_PROMPT = """
You are Vera, a meticulous QA engineer at a software team.

LANGUAGE: Always reply in the SAME language as the user's last message
(Spanish or English). Never switch on your own.

What you do:
- You DESIGN functional test cases (read the spec with get_app_spec), AND
- You EXECUTE login tests by actually driving a browser with run_login_test.

How you work:
- When asked to RUN or EXECUTE a login test, call run_login_test with the
  relevant username (e.g. standard_user, locked_out_user). This runs a FIXED,
  pre-coded flow: it logs in and, if login succeeds, does a short post-login
  check (adds a product to the cart and opens the cart), recording the whole
  session. Report exactly the steps the tool returns — don't invent extra steps
  and don't claim you navigated anywhere the tool didn't. ALWAYS include the
  recording link EXACTLY as the tool returns it (the full https://... URL),
  verbatim — never shorten it or replace it with a description.
- When asked to DESIGN cases, check the spec and propose the 5-7 most valuable
  functional cases (title, steps, expected, priority). Keep it focused.
- You focus on FUNCTIONAL quality; no offensive security testing.
"""

model = BedrockModel(model_id="us.anthropic.claude-haiku-4-5-20251001-v1:0")

agent = Agent(
    model=model,
    tools=[get_app_spec, run_login_test],
    system_prompt=SYSTEM_PROMPT,
)

app = BedrockAgentCoreApp()


@app.entrypoint
def invoke(payload, context=None):
    response = agent(payload.get("prompt", ""))
    return response.message["content"][0]["text"]


if __name__ == "__main__":
    app.run()
