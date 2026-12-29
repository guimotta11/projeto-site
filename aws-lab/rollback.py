"""Test the ECS circuit breaker against the dedicated course catalog stack."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

import boto3


def session_for(region, profile):
    cli = [os.environ.get("AWS_CLI", "aws"), "configure", "export-credentials", "--format", "process"]
    if profile:
        cli.extend(["--profile", profile])
    credentials = json.loads(subprocess.check_output(cli, text=True))
    return boto3.Session(
        aws_access_key_id=credentials["AccessKeyId"],
        aws_secret_access_key=credentials["SecretAccessKey"],
        aws_session_token=credentials.get("SessionToken"),
        region_name=region,
    )


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def probe(url):
    try:
        with urlopen(url, timeout=5) as response:
            return response.status, response.read()
    except HTTPError as error:
        return error.code, b""
    except (URLError, TimeoutError):
        return "network_error", b""


def check_site(url):
    code, data = probe(url + "/")
    require(code == 200 and b"HTML5" in data and b"JavaScript" in data, "Catalog check failed")
    require(probe(url + "/estilos/style.css")[0] == 200, "CSS check failed")
    require(probe(url + "/health") == (200, b"ok\n"), "Health check failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stack-name", required=True)
    parser.add_argument("--region", default="us-east-2")
    parser.add_argument("--profile")
    parser.add_argument("--output", type=Path, default=Path("rollback-evidence.json"))
    args = parser.parse_args()
    session = session_for(args.region, args.profile)
    stack = session.client("cloudformation").describe_stacks(StackName=args.stack_name)["Stacks"][0]
    require(stack["StackStatus"] in ("CREATE_COMPLETE", "UPDATE_COMPLETE"), "Stack is not ready")
    out = {item["OutputKey"]: item["OutputValue"] for item in stack["Outputs"]}
    ecs = session.client("ecs")
    elb = session.client("elbv2")
    service = {"cluster": out["Cluster"], "service": out["Service"]}

    def current_service():
        return ecs.describe_services(cluster=out["Cluster"], services=[out["Service"]])["services"][0]

    def healthy():
        targets = elb.describe_target_health(TargetGroupArn=out["TargetGroup"])["TargetHealthDescriptions"]
        return len(targets) == 1 and targets[0]["TargetHealth"]["State"] == "healthy"

    original = current_service()
    breaker = original["deploymentConfiguration"]["deploymentCircuitBreaker"]
    require(breaker["enable"] and breaker["rollback"], "Automatic rollback is disabled")
    require(original["taskDefinition"] == out["Task"] and len(original["deployments"]) == 1
            and original["deployments"][0]["rolloutState"] == "COMPLETED" and healthy(),
            "Expected a stable catalog deployment")
    check_site(out["SiteUrl"])
    task = ecs.describe_task_definition(taskDefinition=out["Task"])["taskDefinition"]
    image = task["containerDefinitions"][0]["image"]
    repo_uri, digest = image.split("@")
    ecr = session.client("ecr")
    repo_name = repo_uri.split("/", 1)[1]
    bad = ecr.describe_images(repositoryName=repo_name, imageIds=[{"imageTag": "unhealthy"}])
    bad_digest = bad["imageDetails"][0]["imageDigest"]
    require(digest != bad_digest, "The two images must have distinct digests")
    task["containerDefinitions"][0]["image"] = repo_uri + "@" + bad_digest
    keys = ("family", "executionRoleArn", "networkMode", "containerDefinitions",
            "requiresCompatibilities", "cpu", "memory", "runtimePlatform")
    revision = ecs.register_task_definition(**{key: task[key] for key in keys})["taskDefinition"]
    failure_task = revision["taskDefinitionArn"]
    started = datetime.now(timezone.utc)
    ecs.update_service(**service, taskDefinition=failure_task)
    print("Deployed failing revision", revision["revision"], flush=True)

    samples = Counter()
    statuses = []
    deadline = time.monotonic() + 900
    next_poll = 0
    while time.monotonic() < deadline:
        tick = time.monotonic()
        samples[str(probe(out["SiteUrl"] + "/")[0])] += 1
        if tick >= next_poll:
            history = ecs.list_service_deployments(**service)["serviceDeployments"]
            deployment = next((item for item in history if item["createdAt"] >= started), None)
            if deployment:
                status = deployment["status"]
                if not statuses or status != statuses[-1]:
                    statuses.append(status)
                    print(status, flush=True)
                if status == "ROLLBACK_SUCCESSFUL":
                    break
                require(status not in ("ROLLBACK_FAILED", "STOPPED", "SUCCESSFUL"),
                        "Unexpected deployment state: " + status)
            next_poll = tick + 5
        time.sleep(max(0, 2 - (time.monotonic() - tick)))
    else:
        raise RuntimeError("Timed out waiting for automatic rollback")

    restored = current_service()
    require(restored["taskDefinition"] == out["Task"] and restored["runningCount"] == 1
            and healthy(), "The original task is not serving traffic")
    check_site(out["SiteUrl"])
    details = ecs.describe_service_deployments(
        serviceDeploymentArns=[deployment["serviceDeploymentArn"]])["serviceDeployments"][0]
    elapsed = (details["finishedAt"] - details["createdAt"]).total_seconds()
    logs = session.client("logs")
    for _ in range(12):
        failures = logs.filter_log_events(
            logGroupName=out["LogGroup"], startTime=int(started.timestamp() * 1000),
            filterPattern='"/health" "503"')["events"]
        if failures:
            break
        time.sleep(5)
    require(failures, "Missing health check failures in CloudWatch")
    ecs.deregister_task_definition(taskDefinition=failure_task)
    result = {
        "started_utc": started.isoformat(), "region": args.region,
        "initial_revision": int(out["Task"].split(":")[-1]), "failing_revision": revision["revision"],
        "restored_revision": int(restored["taskDefinition"].split(":")[-1]),
        "healthy_digest": digest, "unhealthy_digest": bad_digest,
        "deployment_states_observed": statuses, "deployment_seconds": elapsed,
        "rollback_seconds": (details["finishedAt"] - details["rollback"]["startedAt"]).total_seconds(),
        "circuit_breaker": details["deploymentCircuitBreaker"],
        "http_samples": dict(samples), "sample_interval_seconds": 2,
        "health_503_log_entries": len(failures), "healthy_targets_after": 1,
        "catalog_css_and_health_before_and_after": "passed",
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
