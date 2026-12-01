"""Whole stack in one `cdk deploy` (score sheet crit 4, ADR-001)."""
from pathlib import Path

from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack, Tags
from aws_cdk import aws_apigatewayv2 as apigw
from aws_cdk import aws_apigatewayv2_integrations as integrations
from aws_cdk import aws_cloudfront as cloudfront
from aws_cdk import aws_cloudfront_origins as origins
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as _lambda
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_s3_deployment as s3deploy
from constructs import Construct

SRC = Path(__file__).resolve().parent.parent / "src"
MODEL_ID = "us.anthropic.claude-sonnet-4-6"
FOUNDATION_MODEL = "anthropic.claude-sonnet-4-6"
# Every named resource starts with this prefix so it is easy to find in the AWS console.
PREFIX = "suman-adaptive-router"


class RouterStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Routing log + results. TTL deletes records after 7 days (CR-2).
        table = dynamodb.Table(
            self, "RoutingTable",
            table_name=f"{PREFIX}-routing",
            partition_key=dynamodb.Attribute(name="request_id", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            time_to_live_attribute="ttl",
            removal_policy=RemovalPolicy.DESTROY,
        )

        code = _lambda.Code.from_asset(str(SRC), exclude=["**/__pycache__", "**/*.pyc"])
        env = {"TABLE_NAME": table.table_name, "MODEL_ID": MODEL_ID, "BEDROCK_REGION": "us-east-1"}

        def fn(name, handler, timeout_s, memory=256, extra_env=None, **kw):
            function_name = f"{PREFIX}-{name.removesuffix('Fn').lower()}"  # e.g. suman-adaptive-router-worker
            log_group = logs.LogGroup(self, f"{name}Logs", log_group_name=f"/aws/lambda/{function_name}",
                                      retention=logs.RetentionDays.ONE_WEEK, removal_policy=RemovalPolicy.DESTROY)
            return _lambda.Function(
                self, name,
                function_name=function_name,
                runtime=_lambda.Runtime.PYTHON_3_13,
                handler=handler,
                code=code,
                timeout=Duration.seconds(timeout_s),
                memory_size=memory,
                environment={**env, **(extra_env or {})},
                log_group=log_group,
                **kw,
            )

        # Chaos switch: cdk deploy -c fault_patterns=swarm,hierarchical
        fault_patterns = self.node.try_get_context("fault_patterns") or ""

        worker = fn("WorkerFn", "worker.handler.handler", 900, memory=512,
                    extra_env={"WORKER_BUDGET_SECONDS": "600", "FAULT_PATTERNS": fault_patterns},
                    retry_attempts=0,  # no duplicate runs on async invoke
                    reserved_concurrent_executions=10)  # cost guard: at most 10 runs (Bedrock callers) at once
        submit = fn("SubmitFn", "submit.handler.handler", 10,
                    extra_env={"WORKER_FUNCTION_NAME": worker.function_name})
        status = fn("StatusFn", "status.handler.handler", 10)

        # Least privilege: each function gets only what it uses.
        table.grant_read_write_data(worker)
        table.grant_write_data(submit)
        table.grant_read_data(status)
        worker.grant_invoke(submit)
        worker.add_to_role_policy(iam.PolicyStatement(
            actions=["bedrock:InvokeModel"],
            resources=[
                f"arn:aws:bedrock:{self.region}:{self.account}:inference-profile/{MODEL_ID}",
                f"arn:aws:bedrock:*::foundation-model/{FOUNDATION_MODEL}*",
            ],
        ))

        api = apigw.HttpApi(self, "RouterApi", api_name=f"{PREFIX}-api")
        api.add_routes(path="/submit", methods=[apigw.HttpMethod.POST],
                       integration=integrations.HttpLambdaIntegration("SubmitIntegration", submit))
        api.add_routes(path="/status/{id}", methods=[apigw.HttpMethod.GET],
                       integration=integrations.HttpLambdaIntegration("StatusIntegration", status))

        # Unauthenticated demo: throttle to cap abuse and Bedrock cost.
        stage = api.default_stage.node.default_child
        stage.default_route_settings = apigw.CfnStage.RouteSettingsProperty(
            throttling_burst_limit=10, throttling_rate_limit=5,
        )

        # Frontend: index.html lives in a private S3 bucket and is served by CloudFront.
        # CloudFront also forwards /submit and /status/* to the API, so the page and API share one address
        # (no CORS, and index.html keeps using relative URLs).
        site_bucket = s3.Bucket(
            self, "SiteBucket",
            bucket_name=f"{PREFIX}-frontend-{self.account}",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )
        api_behavior = cloudfront.BehaviorOptions(
            origin=origins.HttpOrigin(f"{api.api_id}.execute-api.{self.region}.amazonaws.com"),
            allowed_methods=cloudfront.AllowedMethods.ALLOW_ALL,
            cache_policy=cloudfront.CachePolicy.CACHING_DISABLED,
            origin_request_policy=cloudfront.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER,
            viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.HTTPS_ONLY,
        )
        site = cloudfront.Distribution(
            self, "Site",
            comment=f"{PREFIX} frontend",
            default_root_object="index.html",
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3BucketOrigin.with_origin_access_control(site_bucket),
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
            ),
            additional_behaviors={"/submit": api_behavior, "/status/*": api_behavior},
        )
        s3deploy.BucketDeployment(
            self, "SitePage",
            destination_bucket=site_bucket,
            distribution=site,
            sources=[s3deploy.Source.asset(str(SRC / "ui"), exclude=["*.py", "__pycache__", "**/__pycache__"])],
        )

        # Tags on every resource in the stack, so the console can be filtered by owner.
        Tags.of(self).add("owner", "suman")
        Tags.of(self).add("project", "adaptive-workflow-router")

        CfnOutput(self, "SiteUrl", value=f"https://{site.distribution_domain_name}")  # open this in a browser
        CfnOutput(self, "ApiUrl", value=api.url or "")
        CfnOutput(self, "TableName", value=table.table_name)
        CfnOutput(self, "WorkerFunctionName", value=worker.function_name)
