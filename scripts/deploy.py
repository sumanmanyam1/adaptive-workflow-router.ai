#!/usr/bin/env python3
"""Deploy the whole stack after the safety checks: account confirmation, bootstrap check, tests, and a diff.

Usage:
  python scripts/deploy.py --profile <aws-profile> --dry-run     # run every check and show `cdk diff`; deploy nothing
  python scripts/deploy.py --profile <aws-profile>               # same checks, then asks you to type the account id and deploys
  python scripts/deploy.py --profile <aws-profile> --fault-patterns collaborative,hierarchical   # chaos option
  python scripts/deploy.py --profile <aws-profile> --confirm-account <12-digit id> [--skip-tests]   # non-interactive

Steps: show the account -> check the CDK bootstrap stack exists -> run the offline tests -> `cdk diff` -> confirm -> `cdk deploy`.
Note: `cdk diff` uploads the synthesized template to the CDK assets bucket and creates a temporary change set
(CDK removes the change set itself). It creates no stack.
The undo is scripts/destroy.py. Sign in first if needed (for SSO: aws sso login --profile <aws-profile>).
"""
import argparse
import subprocess
import sys

from stackutil import (BUSY, FAULT_CHOICES, REGION, ROOT, STACK, cdk_env, confirmed, describe_stack,
                       export_credentials, identity, parse_outputs, print_identity)


def check_fault_patterns(raw):
    """Return the cleaned comma list, or exit if a name is not a pattern in the fallback chain."""
    names = [n.strip() for n in raw.split(",") if n.strip()]
    bad = [n for n in names if n not in FAULT_CHOICES]
    if bad:
        sys.exit(f"Unknown pattern(s) in --fault-patterns: {bad}. Choose from {list(FAULT_CHOICES)}.")
    return ",".join(names)


def main():
    ap = argparse.ArgumentParser(description="Deploy the whole stack after the safety checks.")
    ap.add_argument("--profile", required=True, help="AWS profile to use (never guessed)")
    ap.add_argument("--dry-run", action="store_true", help="run the checks and `cdk diff`, then stop")
    ap.add_argument("--confirm-account", help="the 12-digit account id, for non-interactive use")
    ap.add_argument("--skip-tests", action="store_true", help="do not run the offline tests first")
    ap.add_argument("--fault-patterns", default="", help="chaos option: patterns forced to underperform, comma separated")
    args = ap.parse_args()
    faults = check_fault_patterns(args.fault_patterns)

    who = identity(args.profile)
    account = who["Account"]
    print_identity(args.profile, who)

    # 1. bootstrap (needed once per account and region)
    if describe_stack("CDKToolkit", args.profile) is None:
        sys.exit(f"\nThis account has no CDK bootstrap stack in {REGION}. Run it once, then try again:\n"
                 f"  cdk bootstrap aws://{account}/{REGION} --profile {args.profile}")
    print("Bootstrap : CDKToolkit stack found")

    # 2. current state of our stack
    stack = describe_stack(STACK, args.profile)
    status = None if stack is None else stack["StackStatus"]
    print(f"Stack status : {status or 'not deployed yet (this will create it)'}")
    if status and BUSY in status:
        sys.exit("The stack is busy (an update or delete is already running). Try again when it has finished.")
    if status and status.endswith(("ROLLBACK_COMPLETE", "ROLLBACK_FAILED", "CREATE_FAILED")):
        sys.exit(f"The stack is in a failed state ({status}). Delete it first: python scripts/destroy.py --profile {args.profile}")
    if faults:
        print(f"Chaos option : these patterns will be forced to underperform for every request: {faults}")

    # 3. offline tests
    if args.skip_tests:
        print("Tests   : skipped (--skip-tests)")
    else:
        print("\nRunning the offline tests first...")
        rc = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT).returncode
        if rc != 0:
            sys.exit("The tests failed, so nothing was deployed. Fix them, or pass --skip-tests if you accept the risk.")

    # 4. diff
    ctx = ["-c", f"fault_patterns={faults}"] if faults else []
    env = cdk_env(account, export_credentials(args.profile))
    print("\nWhat would change (cdk diff):\n")
    rc = subprocess.run(["cdk", "diff", STACK, *ctx], cwd=ROOT, env=env).returncode
    if rc != 0:
        sys.exit(f"cdk diff failed with exit code {rc}, so nothing was deployed.")

    if args.dry_run:
        print("\nDry run: nothing was deployed.")
        return 0

    # 5. confirm and deploy
    typed = args.confirm_account if args.confirm_account is not None else input(
        f"\nType the account id ({account}) to deploy these changes, or anything else to cancel: ")
    if not confirmed(typed, account):
        print("Cancelled. Nothing was deployed.")
        return 2
    print(f"\nRunning: cdk deploy {STACK} --require-approval never   (temporary credentials from profile {args.profile})")
    print("A first deploy takes about 5 minutes because of CloudFront.\n")
    rc = subprocess.run(["cdk", "deploy", STACK, "--require-approval", "never", *ctx],
                        cwd=ROOT, env=env).returncode
    if rc != 0:
        sys.exit(f"cdk deploy failed with exit code {rc}. If the stack rolled back, run scripts/destroy.py before retrying.")

    stack = describe_stack(STACK, args.profile)
    out = parse_outputs(stack) if stack else {}
    print(f"\nDone: stack status {stack['StackStatus'] if stack else 'unknown'}.")
    for key in ("SiteUrl", "ApiUrl"):
        if key in out:
            print(f"  {key}: {out[key]}")
    print("Evidence run: python scripts/run_demo.py --api <ApiUrl>")
    print("To remove everything again: python scripts/destroy.py --profile <profile>")
    return 0


if __name__ == "__main__":
    sys.exit(main())
