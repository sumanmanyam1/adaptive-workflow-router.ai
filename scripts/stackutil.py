"""Helpers shared by scripts/deploy.py and scripts/destroy.py (no AWS calls happen on import)."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STACK = "suman-adaptive-router"  # must match the stack id in app.py (tests/test_scripts.py checks this)
REGION = "us-east-1"
BUSY = "_IN_PROGRESS"
FAULT_CHOICES = ("collaborative", "hierarchical", "swarm", "direct")  # same names as FALLBACK_CHAIN in config.py


def confirmed(typed, account):
    """The account id must be typed exactly. Anything else (including 'y' or 'yes') declines."""
    return typed.strip() == account


def aws(args, profile, region=REGION):
    """Run an AWS CLI command. Returns (ok, stdout, stderr)."""
    cmd = ["aws", *args, "--profile", profile, "--region", region, "--output", "json"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode == 0, r.stdout, r.stderr


def identity(profile):
    ok, out, err = aws(["sts", "get-caller-identity"], profile)
    if not ok:
        sys.exit(f"Cannot read the AWS identity for profile {profile!r}. Sign in first "
                 f"(SSO: aws sso login --profile {profile}).\n{err.strip()}")
    return json.loads(out)


def describe_stack(name, profile):
    """Return the stack's description dict, or None if the stack does not exist."""
    ok, out, err = aws(["cloudformation", "describe-stacks", "--stack-name", name], profile)
    if ok:
        return json.loads(out)["Stacks"][0]
    if "does not exist" in err:
        return None
    sys.exit(f"Could not read stack {name}:\n{err.strip()}")


def stack_status(profile):
    stack = describe_stack(STACK, profile)
    return None if stack is None else stack["StackStatus"]


def parse_outputs(stack):
    """CloudFormation outputs as a plain {name: value} dict."""
    return {o["OutputKey"]: o["OutputValue"] for o in stack.get("Outputs", [])}


def export_credentials(profile):
    """Temporary credentials for the profile, from the AWS CLI. cdk's own SDK could not use this SSO sign-in
    (it reported NoCredentials) although the AWS CLI could. The values are only handed to the child process;
    they are never printed or written to disk."""
    r = subprocess.run(["aws", "configure", "export-credentials", "--profile", profile, "--format", "process"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"Cannot get temporary credentials for profile {profile!r}. Sign in first "
                 f"(SSO: aws sso login --profile {profile}).\n{r.stderr.strip()}")
    c = json.loads(r.stdout)
    return {"AWS_ACCESS_KEY_ID": c["AccessKeyId"], "AWS_SECRET_ACCESS_KEY": c["SecretAccessKey"],
            "AWS_SESSION_TOKEN": c["SessionToken"]}


def cdk_env(account, creds):
    """Environment for the cdk CLI: explicit temporary credentials and no AWS_PROFILE (so cdk does not try its own SSO)."""
    env = {k: v for k, v in os.environ.items() if k not in ("AWS_PROFILE", "AWS_DEFAULT_PROFILE")}
    return {**env, **creds, "AWS_REGION": REGION, "AWS_DEFAULT_REGION": REGION,
            "CDK_DEFAULT_ACCOUNT": account, "CDK_DEFAULT_REGION": REGION,
            "JSII_RUNTIME_PACKAGE_CACHE": os.environ.get("JSII_RUNTIME_PACKAGE_CACHE", "disabled")}


def print_identity(profile, who):
    print(f"Profile : {profile}")
    print(f"Account : {who['Account']}")
    print(f"Signed in as : {who['Arn']}")
    print(f"Region  : {REGION}")
    print(f"Stack   : {STACK}")
