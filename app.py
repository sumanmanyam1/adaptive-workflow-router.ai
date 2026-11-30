#!/usr/bin/env python3
import os

import aws_cdk as cdk

from infra.router_stack import RouterStack

app = cdk.App()
RouterStack(
    app, "AdaptiveWorkflowRouter",
    env=cdk.Environment(account=os.getenv("CDK_DEFAULT_ACCOUNT"), region="us-east-1"),
)
app.synth()
