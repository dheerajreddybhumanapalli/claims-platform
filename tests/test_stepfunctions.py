import boto3
import pytest
from moto import mock_aws

from claims.pipeline.stepfunctions import StepFunctionsWorkflow

ASL = '{"StartAt":"A","States":{"A":{"Type":"Pass","End":true}}}'


@mock_aws
def test_start_execution_returns_arn():
    sfn = boto3.client("stepfunctions", region_name="us-east-1")
    arn = sfn.create_state_machine(
        name="claims",
        definition=ASL,
        roleArn="arn:aws:iam::123456789012:role/r",
    )["stateMachineArn"]

    wf = StepFunctionsWorkflow(state_machine_arn=arn, region="us-east-1")
    exec_arn = wf.start("claim-1")

    assert exec_arn.startswith("arn:aws:states:")


def test_requires_arn():
    with pytest.raises(ValueError):
        StepFunctionsWorkflow(state_machine_arn="")


def test_build_workflow_selects_local_by_default():
    from claims.config import Settings
    from claims.pipeline.local import LocalWorkflow
    from claims.pipeline.stepfunctions import build_workflow

    wf = build_workflow(
        Settings(),
        session_factory=None,
        store=None,
        assessor=None,
        adjudicator=None,
        queue=None,
    )
    assert isinstance(wf, LocalWorkflow)
