"""
Level 05 — Stop a running session with boto3 to save costs.

Sessions auto-terminate after the idle timeout, but you can stop them early.
Fill in the same ARN and session ID you used to invoke, then run:
    python stop_session.py
"""

import os
import boto3

REGION = os.environ.get("AWS_REGION") or boto3.session.Session().region_name
if not REGION:
    raise SystemExit("No AWS region set. Run: export AWS_REGION=<your-region>  (e.g. us-east-1, or configure your profile)")
AGENT_RUNTIME_ARN = "arn:aws:bedrock-agentcore:us-east-1:<account-id>:runtime/<vera-id>"

client = boto3.client("bedrock-agentcore", region_name=REGION)

response = client.stop_runtime_session(
    agentRuntimeArn=AGENT_RUNTIME_ARN,
    runtimeSessionId="vera-session-0001-needs-to-be-33-plus-characters",
    qualifier="DEFAULT",
)

print("Session stop requested.")
print(response)
