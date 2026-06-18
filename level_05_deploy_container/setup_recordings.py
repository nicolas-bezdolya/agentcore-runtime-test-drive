"""
Level 04 — create the S3 bucket where Vera uploads her session recordings.

Single source of truth: set the name once, then this script, the Dockerfile,
and the IAM step all reuse it.

    export RECORDINGS_BUCKET=vera-recordings-<something-unique>
    python setup_recordings.py
"""

import os
import sys
import boto3
from botocore.exceptions import ClientError

# Read from the env var so the name is defined in ONE place (the export above).
BUCKET = os.environ.get("RECORDINGS_BUCKET", "").strip()


def main():
    # Fail early with a clear message if the bucket name wasn't exported
    # (otherwise S3 throws a cryptic "invalid bucket name" on the placeholder).
    if not BUCKET or "<" in BUCKET or ">" in BUCKET:
        print("RECORDINGS_BUCKET is not set (or still has the placeholder).")
        print("Set a globally-unique name first, then re-run:")
        print("  export RECORDINGS_BUCKET=vera-recordings-<your-suffix>")
        print("  python setup_recordings.py")
        sys.exit(1)

    s3 = boto3.client("s3")
    # Pin the region explicitly from AWS_REGION. Without it, boto3 silently falls
    # back to us-east-1, and the bucket ends up in a different region than the
    # runtime — which breaks the presigned-URL region match.
    region = (os.environ.get("AWS_REGION")
              or os.environ.get("AWS_DEFAULT_REGION")
              or s3.meta.region_name)
    if not region:
        print("AWS_REGION is not set. Set it so the bucket lands in the SAME region")
        print("as the agent you deploy, then re-run:")
        print("  export AWS_REGION=<your-region>   # e.g. us-east-1, us-west-2")
        print("  python setup_recordings.py")
        sys.exit(1)

    s3 = boto3.client("s3", region_name=region)

    try:
        if region == "us-east-1":
            s3.create_bucket(Bucket=BUCKET)
        else:
            s3.create_bucket(
                Bucket=BUCKET,
                CreateBucketConfiguration={"LocationConstraint": region},
            )
        print(f"Created bucket: {BUCKET}  (region {region})")
    except ClientError as e:
        code = e.response["Error"]["Code"]
        if code in ("BucketAlreadyOwnedByYou", "BucketAlreadyExists"):
            print(f"Bucket already exists: {BUCKET}")
        else:
            print(f"Could not create bucket: {e}")
            sys.exit(1)

    print("\nKeep using this bucket for the rest of the workshop:")
    print(f"  export RECORDINGS_BUCKET={BUCKET}")
    print(f"\nAnd it goes in the Dockerfile (Step 4):\n  ENV RECORDINGS_BUCKET={BUCKET}")


if __name__ == "__main__":
    main()
