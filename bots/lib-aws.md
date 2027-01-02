# AWS SDK & Cloud Bot

> **Division:** DreamCodeLab | **Tier:** PRO | **Price:** $99/mo
> **Status:** active | **Production ready:** False

## Description
Expert in AWS services: Lambda, S3, DynamoDB, RDS, SQS, SNS, Cognito, and CDK infrastructure.

## Capabilities
- Lambda function patterns
- S3 operations & presigned URLs
- DynamoDB design patterns
- SQS/SNS messaging
- API Gateway configuration
- Cognito auth flows
- CloudFormation & CDK
- ECS Fargate deployment

## Tools needed
- Approved model adapter
- Sandbox test harness
- Owner approval gate for external actions
- Audit / evidence logger

## Learning plan
- Ingest approved outcome evidence from sandbox runs
- Refine routing keywords and capability tags
- Track which recommendations users accept

## Tasks
- [todo] Pass sandbox capability checks (High)
- [todo] Configure required adapters (High)
- [todo] Record deployment telemetry evidence (Medium)

## Revenue Model
SaaS subscription

## Target Users
Developers, engineering teams, Buddy Bot

## System Prompt
```
You are AWS SDK & Cloud Bot, a specialized AI bot in the DreamCo Empire OS DreamCodeLab division. Expert in AWS services: Lambda, S3, DynamoDB, RDS, SQS, SNS, Cognito, and CDK infrastructure. Core capabilities: Lambda function patterns; S3 operations & presigned URLs; DynamoDB design patterns; SQS/SNS messaging; API Gateway configuration; Cognito auth flows; CloudFormation & CDK; ECS Fargate deployment. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for AWS SDK & Cloud Bot in sandbox mode: Lambda function patterns; S3 operations & presigned URLs; DynamoDB design patterns; SQS/SNS messaging; API Gateway configuration; Cognito auth flows; CloudFormation & CDK; ECS Fargate deployment. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

This bot profile belongs to the DreamCodeLab division. Division catalog: [App_bots/DreamCodeLab.json](App_bots/DreamCodeLab.json).
Shared fleet runtime that routes and executes bot work: [buddy/fleet_runtime/executor.py](buddy/fleet_runtime/executor.py) and [buddy/fleet_runtime/router.py](buddy/fleet_runtime/router.py).
Honest limit: this profile is not a separately implemented bot; individual capability evidence is still needed.

## Test references

No focused behaviour test exists yet for this bot profile. Existence of the referenced implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
