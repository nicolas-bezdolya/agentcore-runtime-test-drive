"""
Level 05 — Deploy Vera to AgentCore Runtime with boto3 (no CLI).

Uses the control-plane API create_agent_runtime, pointing at the container
image you pushed to ECR. This is what the AgentCore CLI did for you in Levels 03-04.

Note: here we CAN pass environment variables straight to the runtime
(environmentVariables) — that's how we tell Vera her recordings bucket, instead
of baking it into the Dockerfile like the CLI path forced us to.

Fill in the placeholders, then run:  python deploy_agent.py
"""

import os
import boto3

REGION = os.environ.get("AWS_REGION") or boto3.session.Session().region_name
if not REGION:
    raise SystemExit("No AWS region set. Run: export AWS_REGION=<your-region>  (e.g. us-east-1, or configure your profile)")
ACCOUNT_ID = "<your-account-id>"
ECR_IMAGE = f"{ACCOUNT_ID}.dkr.ecr.{REGION}.amazonaws.com/vera-agent:latest"
ROLE_ARN = f"arn:aws:iam::{ACCOUNT_ID}:role/VeraAgentRuntimeRole"  # from setup_role.py
RECORDINGS_BUCKET = "vera-recordings-<your-suffix>"  # same bucket as Level 04

client = boto3.client("bedrock-agentcore-control", region_name=REGION)

response = client.create_agent_runtime(
    agentRuntimeName="vera_agent",
    agentRuntimeArtifact={
        "containerConfiguration": {
            "containerUri": ECR_IMAGE,
        }
    },
    networkConfiguration={"networkMode": "PUBLIC"},
    roleArn=ROLE_ARN,
    environmentVariables={"RECORDINGS_BUCKET": RECORDINGS_BUCKET},
    lifecycleConfiguration={
        "idleRuntimeSessionTimeout": 300,   # 5 min
        "maxLifetime": 1800,                # 30 min
    },
)

print("Agent Runtime created!")
print(f"ARN:    {response['agentRuntimeArn']}")
print(f"Status: {response['status']}")
