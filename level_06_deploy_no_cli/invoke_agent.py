"""
Level 05 — Invoke Vera with boto3 (no CLI).

Uses the data-plane API invoke_agent_runtime. Same browsing Vera, called
programmatically — this is how you'd wire her into your own backend or CI/CD.

Fill in the agentRuntimeArn (printed by deploy_agent.py), then run:
    python invoke_agent.py
"""

import os
import boto3
import json

REGION = os.environ.get("AWS_REGION") or boto3.session.Session().region_name
if not REGION:
    raise SystemExit("No AWS region set. Run: export AWS_REGION=<your-region>  (e.g. us-east-1, or configure your profile)")
AGENT_RUNTIME_ARN = "arn:aws:bedrock-agentcore:us-east-1:<account-id>:runtime/<vera-id>"

client = boto3.client("bedrock-agentcore", region_name=REGION)

payload = json.dumps({"prompt": "Ejecutá el test de login con el usuario standard_user"})

response = client.invoke_agent_runtime(
    agentRuntimeArn=AGENT_RUNTIME_ARN,
    runtimeSessionId="vera-session-0001-needs-to-be-33-plus-characters",  # 33+ chars
    payload=payload,
    qualifier="DEFAULT",
)

body = response["response"].read()
print("Vera's response:\n")
print(json.loads(body))
