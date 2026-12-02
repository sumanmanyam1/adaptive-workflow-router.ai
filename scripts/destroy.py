#!/usr/bin/env python3
"""Delete the whole deployed stack (everything `cdk deploy` created) after confirming the AWS account.

Usage:
  python scripts/destroy.py --profile <aws-profile> --dry-run    # show the account and what would be deleted; change nothing
  python scripts/destroy.py --profile <aws-profile>              # asks you to type the account id, then runs cdk destroy
  python scripts/destroy.py --profile <aws-profile> --confirm-account <12-digit id>   # non-interactive

Deleted: the DynamoDB table and its records, the Lambdas, the API, the CloudFront distribution, the S3 bucket
(emptied first), their IAM roles and log groups.
Not touched: the shared CDK bootstrap stack (CDKToolkit), your code, git history and evidence files.
Sign in first if needed (for SSO: aws sso login --profile <aws-profile>).
"""
import argparse
import collections
import json
import subprocess
import sys

from stackutil import (BUSY, ROOT, STACK, aws, cdk_env, confirmed, export_credentials, identity,
                       print_identity, stack_status)


def resource_summary(profile):
    ok, out, err = aws(["cloudformation", "list-stack-resources", "--stack-name", STACK], profile)
    if not ok:
        sys.exit(f"Could not list the stack's resources:\n{err.strip()}")
    items = json.loads(out)["StackResourceSummaries"]
    return collections.Counter(i["ResourceType"] for i in items), len(items)


def main():
    ap = argparse.ArgumentParser(description="Delete the whole stack after confirming the AWS account.")
    ap.add_argument("--profile", required=True, help="AWS profile to use (never guessed)")
    ap.add_argument("--dry-run", action="store_true", help="show what would be deleted, then stop")
    ap.add_argument("--confirm-account", help="the 12-digit account id, for non-interactive use")
    args = ap.parse_args()

    who = identity(args.profile)
    account = who["Account"]
    print_identity(args.profile, who)

    status = stack_status(args.profile)
    if status is None:
        print("\nThe stack does not exist in this account and region. Nothing to delete.")
        return 0
    print(f"Status  : {status}")
    if BUSY in status:
        sys.exit("The stack is busy (an update or delete is already running). Try again when it has finished.")

    counts, total = resource_summary(args.profile)
    print(f"\nThis will permanently delete {total} resources:")
    for rtype, n in sorted(counts.items()):
        print(f"  {n:>2}  {rtype}")
    print("\nThe DynamoDB table and all its records go with it. The CDK bootstrap stack (CDKToolkit) stays.")

    if args.dry_run:
        print("\nDry run: nothing was deleted.")
        return 0

    typed = args.confirm_account if args.confirm_account is not None else input(
        f"\nType the account id ({account}) to delete the stack, or anything else to cancel: ")
    if not confirmed(typed, account):
        print("Cancelled. Nothing was deleted.")
        return 2

    print(f"\nRunning: cdk destroy {STACK} --force   (temporary credentials from profile {args.profile})")
    print("CloudFront can take a few minutes to delete. Please wait...\n")
    rc = subprocess.run(["cdk", "destroy", STACK, "--force"], cwd=ROOT, env=cdk_env(account, export_credentials(args.profile))).returncode
    if rc != 0:
        sys.exit(f"cdk destroy failed with exit code {rc}. Run this script again to retry.")

    after = stack_status(args.profile)
    if after is None:
        print(f"\nDone: stack {STACK} no longer exists. Cost has stopped.")
        return 0
    sys.exit(f"cdk destroy finished but the stack still shows status {after}. Check the CloudFormation console.")


if __name__ == "__main__":
    sys.exit(main())
