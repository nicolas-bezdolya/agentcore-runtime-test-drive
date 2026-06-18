"""
Level 07 — Create a custom Browser Tool with session recording to S3 (boto3).

The DEFAULT browser gives you a live view but does NOT record to S3. To get
recordings, you create a custom browser ONCE with recording enabled — no
recording code, no manual upload (compare Level 05's by-hand plumbing).

This needs an execution role the BROWSER assumes to write to your bucket.

Run:  export RECORDINGS_BUCKET=...   (reuse the Level 05 bucket)
      python setup_browser.py
Prints the browser identifier — set it as BROWSER_IDENTIFIER for the agent.
"""

import os
import json
import uuid
import time
import boto3

REGION = os.environ.get("AWS_REGION") or boto3.session.Session().region_name
if not REGION:
    raise SystemExit("No AWS region set. Run: export AWS_REGION=<your-region>  (e.g. us-east-1, or configure your profile)")
RECORDINGS_BUCKET = os.environ.get("RECORDINGS_BUCKET", "")
if not RECORDINGS_BUCKET or "<your-suffix>" in RECORDINGS_BUCKET:
    raise SystemExit("Set the recordings bucket first: export RECORDINGS_BUCKET=vera-recordings-<your-suffix>  (reuse the Level 05 bucket)")
ROLE_NAME = "AgentCoreBrowserRecordingRole"
BROWSER_NAME = "VeraRecordingBrowser"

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
            "Sid": "S3Recordings",
            "Effect": "Allow",
            "Action": ["s3:PutObject", "s3:GetObject", "s3:ListBucket",
                       "s3:ListMultipartUploadParts", "s3:AbortMultipartUpload"],
            "Resource": [
                f"arn:aws:s3:::{RECORDINGS_BUCKET}",
                f"arn:aws:s3:::{RECORDINGS_BUCKET}/*",
            ],
        },
        {
            "Sid": "Logs",
            "Effect": "Allow",
            "Action": ["logs:CreateLogGroup", "logs:CreateLogStream",
                       "logs:PutLogEvents", "logs:DescribeLogStreams"],
            "Resource": "*",
        },
    ],
}


def ensure_role():
    try:
        role = iam.create_role(
            RoleName=ROLE_NAME,
            AssumeRolePolicyDocument=json.dumps(trust_policy),
            Description="Role the AgentCore Browser assumes to record sessions to S3",
        )
        arn = role["Role"]["Arn"]
        print(f"Created role: {arn}")
    except iam.exceptions.EntityAlreadyExistsException:
        arn = iam.get_role(RoleName=ROLE_NAME)["Role"]["Arn"]
        print(f"Role already exists: {arn}")

    iam.put_role_policy(
        RoleName=ROLE_NAME,
        PolicyName="AgentCoreBrowserRecordingPolicy",
        PolicyDocument=json.dumps(permissions_policy),
    )
    print("Attached recording permissions.")
    return arn


def main():
    role_arn = ensure_role()

    control = boto3.client("bedrock-agentcore-control", region_name=REGION)

    # IAM is eventually consistent: a freshly written role policy can take a bit
    # to propagate before CreateBrowser accepts it. Retry a few times.
    response = None
    for attempt in range(1, 7):
        try:
            response = control.create_browser(
                name=BROWSER_NAME,
                description="Vera's browser with session recording to S3",
                networkConfiguration={"networkMode": "PUBLIC"},
                executionRoleArn=role_arn,
                clientToken=str(uuid.uuid4()),
                recording={
                    "enabled": True,
                    "s3Location": {"bucket": RECORDINGS_BUCKET, "prefix": "browser-recordings"},
                },
            )
            break
        except control.exceptions.ValidationException as e:
            if "does not have permission" in str(e) and attempt < 6:
                print(f"Role policy still propagating, retrying ({attempt}/6)...")
                time.sleep(10)
            else:
                raise

    browser_id = response.get("browserId") or response.get("browserIdentifier")
    print(f"\nCreated recording browser: {browser_id}")
    print(f"Recordings will land in: s3://{RECORDINGS_BUCKET}/browser-recordings/")
    print(f"\nSet this for the agent:\n  export BROWSER_IDENTIFIER={browser_id}")


if __name__ == "__main__":
    main()
