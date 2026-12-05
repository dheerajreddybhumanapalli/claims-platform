"""AWS Step Functions adapter.

Each step of the state machine is a Lambda/ECS task; this class only starts the
execution. The state machine definition lives in ``infra/stepfunctions/claims.asl.json``.
"""

import json

import boto3


class StepFunctionsWorkflow:
    def __init__(self, state_machine_arn: str, region: str = "us-east-1"):
        if not state_machine_arn:
            raise ValueError("StepFunctionsWorkflow requires a state_machine_arn")
        self.state_machine_arn = state_machine_arn
        self.client = boto3.client("stepfunctions", region_name=region)

    def start(self, claim_id: str) -> str:
        resp = self.client.start_execution(
            stateMachineArn=self.state_machine_arn,
            input=json.dumps({"claim_id": claim_id}),
        )
        return resp["executionArn"]


def build_workflow(settings, *, session_factory, store, assessor, adjudicator, queue):
    """Pick the adapter named by ``settings.workflow_backend``."""
    if settings.workflow_backend == "stepfunctions":
        return StepFunctionsWorkflow(
            state_machine_arn=settings.state_machine_arn, region=settings.aws_region
        )

    from .local import LocalWorkflow

    return LocalWorkflow(
        session_factory=session_factory,
        store=store,
        assessor=assessor,
        adjudicator=adjudicator,
        queue=queue,
        review_confidence=settings.review_confidence,
    )
