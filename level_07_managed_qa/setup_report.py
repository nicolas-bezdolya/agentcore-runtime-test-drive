"""
Level 07 (optional) — Create a CUSTOM Code Interpreter that can write to S3.

The DEFAULT Code Interpreter runs in an isolated sandbox with NO network and NO
S3 access — great for analysis, but it can't push a file out. To get a
DOWNLOADABLE chart, you create a custom Code Interpreter ONCE with:
  - networkMode PUBLIC  (so it can reach S3), and
  - an execution role the sandbox assumes to write to your bucket.

Vera then saves a matplotlib chart, uploads it with `aws s3 cp`, and the agent
returns a presigned link. We reuse the Level 05 recordings bucket (new prefix).

Run:  export RECORDINGS_BUCKET=...   (reuse the Level 05 bucket)
      python setup_report.py
Prints the identifier — set it as REPORT_CI_IDENTIFIER for the agent.
"""

import os
import json
import time
import boto3

REGION = os.environ.get("AWS_REGION") or boto3.session.Session().region_name
if not REGION:
    raise SystemExit("No AWS region set. Run: export AWS_REGION=<your-region>  (e.g. us-east-1, or configure your profile)")
RECORDINGS_BUCKET = os.environ.get("RECORDINGS_BUCKET", "")
if not RECORDINGS_BUCKET or "<your-suffix>" in RECORDINGS_BUCKET:
    raise SystemExit("Set the recordings bucket first: export RECORDINGS_BUCKET=vera-recordings-<your-suffix>  (reuse the Level 05 bucket)")
REPORT_PREFIX = "qa-reports"
ROLE_NAME = "AgentCoreReportInterpreterRole"
CI_NAME = "VeraReportInterpreter"

iam = boto3.client("iam")
account_id = boto3.client("sts").get_caller_identity()["Account"]

# Trust: the Code Interpreter (a bedrock-agentcore resource) assumes this role.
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

# What the sandbox needs to push the chart up (the `aws s3 cp` runs as this role).
permissions_policy = {
    "Version": "2012-10-17",
    "Statement": [{
        "Sid": "S3Reports",
        "Effect": "Allow",
        "Action": ["s3:PutObject", "s3:GetObject", "s3:ListBucket"],
        "Resource": [
            f"arn:aws:s3:::{RECORDINGS_BUCKET}",
            f"arn:aws:s3:::{RECORDINGS_BUCKET}/*",
        ],
    }],
}


def ensure_role():
    try:
        role = iam.create_role(
            RoleName=ROLE_NAME,
            AssumeRolePolicyDocument=json.dumps(trust_policy),
            Description="Role the custom Code Interpreter assumes to write report charts to S3",
        )
        arn = role["Role"]["Arn"]
        print(f"Created role: {arn}")
    except iam.exceptions.EntityAlreadyExistsException:
        arn = iam.get_role(RoleName=ROLE_NAME)["Role"]["Arn"]
        # Refresh the trust policy in case it was created differently before.
        iam.update_assume_role_policy(RoleName=ROLE_NAME, PolicyDocument=json.dumps(trust_policy))
        print(f"Role already exists: {arn}")

    iam.put_role_policy(
        RoleName=ROLE_NAME,
        PolicyName="AgentCoreReportInterpreterPolicy",
        PolicyDocument=json.dumps(permissions_policy),
    )
    print("Attached S3 write permissions.")
    return arn


def write_agent_policy(ci_id):
    """Policy the AGENT (your user locally / the Runtime exec role on deploy) needs
    to USE this custom CI and read the chart back for the presigned URL."""
    policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "UseCustomCodeInterpreter",
                "Effect": "Allow",
                "Action": [
                    "bedrock-agentcore:StartCodeInterpreterSession",
                    "bedrock-agentcore:InvokeCodeInterpreter",
                    "bedrock-agentcore:StopCodeInterpreterSession",
                    "bedrock-agentcore:GetCodeInterpreter",
                    "bedrock-agentcore:GetCodeInterpreterSession",
                    "bedrock-agentcore:ListCodeInterpreterSessions",
                ],
                "Resource": f"arn:aws:bedrock-agentcore:{REGION}:{account_id}:code-interpreter-custom/{ci_id}",
            },
            {
                "Sid": "ReadReportForPresignedUrl",
                "Effect": "Allow",
                "Action": ["s3:GetObject", "s3:ListBucket"],
                "Resource": [
                    f"arn:aws:s3:::{RECORDINGS_BUCKET}",
                    f"arn:aws:s3:::{RECORDINGS_BUCKET}/*",
                ],
            },
        ],
    }
    path = os.path.join(os.path.dirname(__file__), "report-tools-policy.json")
    with open(path, "w") as f:
        json.dump(policy, f, indent=2)
    return path


def main():
    role_arn = ensure_role()

    control = boto3.client("bedrock-agentcore-control", region_name=REGION)

    # IAM is eventually consistent: a freshly written role + trust policy take a
    # bit to propagate before CreateCodeInterpreter will validate it. Give it a
    # head start, then retry on the role-validation errors that mean "not ready".
    time.sleep(10)
    ci_id = None
    for attempt in range(1, 7):
        try:
            response = control.create_code_interpreter(
                name=CI_NAME,
                description="Vera's Code Interpreter with S3 access for downloadable charts",
                executionRoleArn=role_arn,
                networkConfiguration={"networkMode": "PUBLIC"},
            )
            ci_id = response["codeInterpreterId"]
            print(f"\nCreated report Code Interpreter: {ci_id}")
            break
        except control.exceptions.ConflictException:
            existing = control.list_code_interpreters().get("codeInterpreterSummaries", [])
            ci_id = next(ci["codeInterpreterId"] for ci in existing if ci.get("name") == CI_NAME)
            print(f"\nCode Interpreter already exists: {ci_id}")
            break
        except control.exceptions.ValidationException as e:
            msg = str(e).lower()
            still_propagating = "does not have permission" in msg or "role validation failed" in msg or "trust policy" in msg
            if still_propagating and attempt < 6:
                print(f"Role still propagating, retrying ({attempt}/6)...")
                time.sleep(10)
            else:
                raise

    policy_path = write_agent_policy(ci_id)
    print(f"Charts will land in: s3://{RECORDINGS_BUCKET}/{REPORT_PREFIX}/")
    print(f"\nSet this for the agent:\n  export REPORT_CI_IDENTIFIER={ci_id}")
    print(f"\nFor the DEPLOY exec role, a ready policy was written to:\n  {policy_path}")


if __name__ == "__main__":
    main()
