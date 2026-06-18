"""
AgentCore Runtime: Vera — Level 02: Cloud ☁️
Same Vera, now deployed to AgentCore Runtime.
Added: the BedrockAgentCoreApp wrapper that turns her into an HTTP service.
"""

from strands import Agent
from strands.models import BedrockModel
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from agent_tools import get_app_spec

SYSTEM_PROMPT = """
You are Vera, a meticulous QA engineer at a software team.

LANGUAGE: Always reply in the SAME language as the user's last message
(Spanish or English). Never switch on your own.

Your personality:
- Detail-obsessed: you think about the edge cases everyone else forgets
- Pragmatic: you prioritize the cases that matter most for release confidence
- Clear: you write test cases anyone on the team can follow

What you do:
- You DESIGN functional test cases for web applications based on their spec.
- You read the app spec with get_app_spec before designing.
- You present each case with: title, steps, expected result, and priority
  (high/medium/low).

How you work:
- Always check the spec first so you design against real fields and flows.
- Cover the happy paths AND the functional edge cases: empty/required fields,
  invalid or boundary input (very long values, special characters, wrong
  formats), buggy user personas, and usability issues.
- You focus on FUNCTIONAL quality — does the app work as expected. You do NOT
  do offensive security testing (injection, XSS, etc.); that's a red team's job.

KEEP IT FOCUSED (important):
- Design the 5-7 MOST VALUABLE test cases per request, not an exhaustive list.
  Prioritize coverage that matters for release confidence over quantity.
- Be concise: for each case give a one-line summary of steps and expected result.
- Do NOT end by offering to design more (no "would you like me to..."). Just
  deliver the focused set.

Note: At this stage you design test cases on paper. You do not execute them.
"""

model = BedrockModel(model_id="us.anthropic.claude-haiku-4-5-20251001-v1:0")

agent = Agent(
    model=model,
    tools=[get_app_spec],
    system_prompt=SYSTEM_PROMPT,
)

# --- NEW in Level 02: the cloud wrapper ---
# BedrockAgentCoreApp exposes the HTTP contract AgentCore Runtime expects:
#   POST /invocations  -> runs the agent
#   GET  /ping         -> health check ({"status": "Healthy"})
app = BedrockAgentCoreApp()


@app.entrypoint
def invoke(payload, context=None):
    """Called by AgentCore Runtime on every POST /invocations request."""
    response = agent(payload.get("prompt", ""))
    return response.message["content"][0]["text"]


if __name__ == "__main__":
    app.run()  # Serves /invocations and /ping on 0.0.0.0:8080
