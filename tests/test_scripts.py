"""scripts/deploy.py, scripts/destroy.py and scripts/stackutil.py: the rules that decide what they do. No AWS calls are made."""
import re
from pathlib import Path

import pytest

import deploy
import destroy  # noqa: F401  (importing it proves the script loads)
import stackutil

ROOT = Path(__file__).resolve().parent.parent
ACCOUNT = "123456789012"


@pytest.mark.parametrize("typed,expected", [
    (ACCOUNT, True), (f"  {ACCOUNT}\n", True),
    ("y", False), ("yes", False), ("", False), ("123456789013", False), (ACCOUNT[:-1], False), (ACCOUNT + "0", False),
])
def test_only_the_exact_account_id_confirms(typed, expected):
    assert stackutil.confirmed(typed, ACCOUNT) is expected


def test_stack_name_matches_app_py():
    """If the stack id in app.py changes, the scripts must follow, or they would act on the wrong (or no) stack."""
    app = (ROOT / "app.py").read_text(encoding="utf-8")
    assert re.findall(r'RouterStack\(\s*app,\s*"([^"]+)"', app) == [stackutil.STACK]


def test_region_matches_app_py():
    assert f'region="{stackutil.REGION}"' in (ROOT / "app.py").read_text(encoding="utf-8")


def test_fault_choices_are_the_fallback_chain():
    from common.config import FALLBACK_CHAIN
    assert tuple(stackutil.FAULT_CHOICES) == tuple(FALLBACK_CHAIN)


def test_fault_patterns_are_cleaned_and_validated():
    assert deploy.check_fault_patterns("collaborative, hierarchical") == "collaborative,hierarchical"
    assert deploy.check_fault_patterns("") == ""
    with pytest.raises(SystemExit):
        deploy.check_fault_patterns("collaborative,nope")


def test_outputs_become_a_plain_dict():
    stack = {"Outputs": [{"OutputKey": "SiteUrl", "OutputValue": "https://x"}, {"OutputKey": "ApiUrl", "OutputValue": "https://y"}]}
    assert stackutil.parse_outputs(stack) == {"SiteUrl": "https://x", "ApiUrl": "https://y"}
    assert stackutil.parse_outputs({}) == {}


def test_cdk_gets_explicit_credentials_and_no_profile(monkeypatch):
    """cdk's own SDK reported NoCredentials for the SSO profile, so it is given temporary credentials instead."""
    monkeypatch.setenv("AWS_PROFILE", "should-be-dropped")
    env = stackutil.cdk_env(ACCOUNT, {"AWS_ACCESS_KEY_ID": "a", "AWS_SECRET_ACCESS_KEY": "b", "AWS_SESSION_TOKEN": "c"})
    assert "AWS_PROFILE" not in env and "AWS_DEFAULT_PROFILE" not in env
    assert env["AWS_ACCESS_KEY_ID"] == "a" and env["AWS_SESSION_TOKEN"] == "c"
    assert env["CDK_DEFAULT_ACCOUNT"] == ACCOUNT and env["AWS_REGION"] == stackutil.REGION


def test_scripts_never_print_the_credentials():
    text = (ROOT / "scripts" / "stackutil.py").read_text(encoding="utf-8")
    assert "print(" not in text.split("def export_credentials")[1].split("def cdk_env")[0]
