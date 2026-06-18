"""
Level 05 — Create the AgentCore Runtime execution role (boto3).

This is the IAM role the AgentCore Runtime assumes to run Vera. The AgentCore
CLI created this for you automatically in Levels 03-04; here we do it by hand to
see what's involved.

The role needs:
  - a trust policy allowing bedrock-agentcore.amazonaws.com to assume it
  - permissions to invoke Bedrock models, pull the ECR image, write logs,
    send traces, AND write the session recordings to S3 (like Level 04)

Run:  python setup_role.py
Prints the role ARN you'll pass to deploy_agent.py.
"""

import os
import json
import boto3

REGION = os.environ.get("AWS_REGION") or boto3.session.Session().region_name
if not REGION:
    raise SystemExit("No AWS region set. Run: export AWS_REGION=<your-region>  (e.g. us-east-1, or configure your profile)")
ROLE_NAME = "VeraAgentRuntimeRole"
# Same recordings bucket as Level 04 (Vera uploads her videos here).
RECORDINGS_BUCKET = "vera-recordings-<your-suffix>"

iam = boto3.client("iam")
account_id = boto3.client("sts").get_caller_identity()["Account"]

trust_policy = {
    "Version": "2012-10-17",
    "Statement": [{
        "Effect": "Allow",
        "Principal": {"Service": "bedrock-agentcore.amazonaws.com"},
        "Action": "sts:AssumeRole",
        "Condition": {
            "StringEquals": {"aws:SourceAccount": account_id},
            "ArnLike": {"aws:SourceArn": f"arn:aws:bedrock-agentcore:{REGION}:{account_id}:*"},
        },
    }],
}

permissions_policy = {
    "Version": "2012-10-17",
    "Statement": [
        {
            "Sid": "BedrockModelInvocation",
            "Effect": "Allow",
            "Action": ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
            "Resource": ["arn:aws:bedrock:*::foundation-model/*", f"arn:aws:bedrock:{REGION}:{account_id}:*"],
        },
        {
            "Sid": "ECRImageAccess",
            "Effect": "Allow",
            "Action": ["ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer", "ecr:GetAuthorizationToken"],
            "Resource": "*",
        },
        {
            "Sid": "CloudWatchLogs",
            "Effect": "Allow",
            "Action": ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents",
                       "logs:DescribeLogStreams", "logs:DescribeLogGroups"],
            "Resource": f"arn:aws:logs:{REGION}:{account_id}:log-group:/aws/bedrock-agentcore/runtimes/*",
        },
        {
            "Sid": "Observability",
            "Effect": "Allow",
            "Action": ["xray:PutTraceSegments", "xray:PutTelemetryRecords",
                       "xray:GetSamplingRules", "xray:GetSamplingTargets"],
            "Resource": "*",
        },
        {
            "Sid": "CloudWatchMetrics",
            "Effect": "Allow",
            "Action": "cloudwatch:PutMetricData",
            "Resource": "*",
            "Condition": {"StringEquals": {"cloudwatch:namespace": "bedrock-agentcore"}},
        },
        {
            "Sid": "RecordingsBucketWrite",
            "Effect": "Allow",
            "Action": ["s3:PutObject", "s3:GetObject"],
            "Resource": f"arn:aws:s3:::{RECORDINGS_BUCKET}/*",
        },
    ],
}


def main():
    try:
        role = iam.create_role(
            RoleName=ROLE_NAME,
            AssumeRolePolicyDocument=json.dumps(trust_policy),
            Description="Execution role for Vera on AgentCore Runtime",
        )
        arn = role["Role"]["Arn"]
        print(f"Created role: {arn}")
    except iam.exceptions.EntityAlreadyExistsException:
        arn = iam.get_role(RoleName=ROLE_NAME)["Role"]["Arn"]
        print(f"Role already exists: {arn}")

    iam.put_role_policy(
        RoleName=ROLE_NAME,
        PolicyName="VeraAgentRuntimePolicy",
        PolicyDocument=json.dumps(permissions_policy),
    )
    print("Attached permissions policy.")
    print(f"\nExecution role ARN (use it in deploy_agent.py):\n{arn}")


if __name__ == "__main__":
    main()
