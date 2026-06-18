"""
AgentCore Runtime: Vera — Level 04 browser tool (the "hard way").

Vera EXECUTES a login test by driving a real Chromium browser with Playwright,
RECORDS a video of the session, uploads it to S3, and returns a download link.

This is deliberately the manual path — notice how much plumbing it takes:
  1. install Playwright + Chromium in the container (Dockerfile)
  2. record the video locally (ephemeral filesystem)
  3. upload it to S3 with boto3
  4. generate a presigned URL so a human can watch it
Later, the managed AgentCore Browser Tool does all of this for you.
"""

import os
import glob
import time
import datetime
from contextlib import contextmanager
from email.utils import parsedate_to_datetime

import boto3
import botocore.auth
from botocore.config import Config
from strands import tool

SAUCEDEMO_URL = "https://www.saucedemo.com"
# Set this to your bucket (or via the RECORDINGS_BUCKET env var). See setup_recordings.py.
RECORDINGS_BUCKET = os.environ.get("RECORDINGS_BUCKET", "vera-recordings-<your-suffix>")


def _aws_now():
    """Real AWS time from the Date header of an STS response.

    The container clock can be wrong (skewed), which would make every presigned
    URL born-expired. STS GetCallerIdentity is allowed for any principal and its
    HTTP response carries the authoritative AWS server time.
    """
    resp = boto3.client("sts").get_caller_identity()
    date_hdr = resp["ResponseMetadata"]["HTTPHeaders"]["date"]
    return parsedate_to_datetime(date_hdr)


@contextmanager
def _signing_time(aws_dt):
    """Force botocore's SigV4 signer to use aws_dt as 'now' while presigning, so
    the URL's X-Amz-Date is correct even when the container clock is skewed."""
    aware = aws_dt.astimezone(datetime.timezone.utc)
    if hasattr(botocore.auth, "get_current_datetime"):       # modern botocore
        saved = botocore.auth.get_current_datetime
        botocore.auth.get_current_datetime = lambda: aware
        try:
            yield
        finally:
            botocore.auth.get_current_datetime = saved
    else:                                                    # older botocore (utcnow)
        real = botocore.auth.datetime

        class _DT(real.datetime):
            @classmethod
            def utcnow(cls):
                return aware.replace(tzinfo=None)

        class _Shim:
            datetime = _DT

        botocore.auth.datetime = _Shim
        try:
            yield
        finally:
            botocore.auth.datetime = real


@tool
def run_login_test(username: str, password: str = "secret_sauce"):
    """Run a fixed login smoke test on saucedemo and record it to S3.

    The flow is HARD-CODED here (Playwright selectors): log in, and if it
    succeeds, do a short post-login check — add a product to the cart and open
    the cart — then record the whole session and upload the video to S3.
    Each new scenario would need its own coded function with its own selectors.

    :param username: Username to test (e.g. 'standard_user', 'locked_out_user')
    :param password: Password to use (default: 'secret_sauce')
    """
    from playwright.sync_api import sync_playwright

    rec_dir = "/tmp/vera-rec"
    steps = []
    outcome = "unknown"

    try:
        with sync_playwright() as p:
            # slow_mo makes each action visible in the recording (demo-friendly)
            browser = p.chromium.launch(
                headless=True, slow_mo=700, args=["--no-sandbox"]
            )
            context = browser.new_context(
                record_video_dir=rec_dir,
                record_video_size={"width": 1280, "height": 720},
                viewport={"width": 1280, "height": 720},
            )
            page = context.new_page()

            steps.append(f"navigate to {SAUCEDEMO_URL}")
            page.goto(SAUCEDEMO_URL, wait_until="domcontentloaded")
            page.wait_for_timeout(1200)

            steps.append(f"type username '{username}'")
            page.fill("#user-name", username)
            page.wait_for_timeout(700)
            steps.append("type password")
            page.fill("#password", password)
            page.wait_for_timeout(700)

            steps.append("click Login")
            page.click("#login-button")
            page.wait_for_timeout(2000)

            if "inventory.html" in page.url:
                outcome = "PASS — logged in, reached the inventory page"
                # interact so the recording clearly shows Vera operating the app
                steps.append("add a product to the cart")
                btn = page.query_selector("button.btn_inventory")
                if btn:
                    btn.click()
                    page.wait_for_timeout(1500)
                steps.append("open the cart")
                page.click(".shopping_cart_link")
                page.wait_for_timeout(2000)
                steps.append("scroll the cart page")
                page.mouse.wheel(0, 400)
                page.wait_for_timeout(1500)
            else:
                err = page.query_selector("[data-test='error']")
                outcome = f"BLOCKED — {err.inner_text() if err else 'stayed on login'}"
                page.wait_for_timeout(1500)

            context.close()   # finalizes the .webm video
            browser.close()
    except Exception as e:
        return f"Test for '{username}' failed to run: {e}"

    # --- the manual S3 plumbing ---
    report = f"Test for '{username}':\n  Steps: {' -> '.join(steps)}\n  Result: {outcome}"
    try:
        videos = glob.glob(f"{rec_dir}/*.webm")
        if not videos:
            return report + "\n  Recording: (no video produced)"
        key = f"recordings/{username}-{int(time.time())}.webm"
        # Pin the client to the bucket's region so the presigned URL uses the
        # regional endpoint and the signed host matches it (bucket + runtime in
        # the SAME region). SigV4 is required for presigned URLs that use
        # temporary (STS) credentials, which is what the execution role provides.
        region = (os.environ.get("AWS_REGION")
                  or os.environ.get("AWS_DEFAULT_REGION")
                  or boto3.session.Session().region_name
                  or "us-east-1")
        # Force the modern regional endpoint (dot) + path-style so the signed host
        # is exactly "s3.<region>.amazonaws.com" with no bucket in the host. This
        # avoids the legacy "s3-<region>" (dash) endpoint, whose 301 redirect to the
        # dot host changes the Host header and breaks the SigV4 signature.
        s3 = boto3.client(
            "s3",
            region_name=region,
            endpoint_url=f"https://s3.{region}.amazonaws.com",
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )
        s3.upload_file(videos[0], RECORDINGS_BUCKET, key)

        # Clock check (stays in the response/logs) + authoritative AWS time.
        aws_dt = _aws_now()
        report += (
            f"\n  Container UTC clock: {datetime.datetime.now(datetime.timezone.utc).isoformat()}"
            f"\n  AWS server time:     {aws_dt.isoformat()}"
        )

        # Sign with AWS time so the link isn't born-expired if the container
        # clock is skewed (a known AgentCore Runtime quirk in some instances).
        with _signing_time(aws_dt):
            url = s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": RECORDINGS_BUCKET, "Key": key},
                ExpiresIn=3600,
            )
        return report + f"\n  Recording (download link, valid 1h): {url}"
    except Exception as e:
        return report + f"\n  Recording upload failed: {e}"
