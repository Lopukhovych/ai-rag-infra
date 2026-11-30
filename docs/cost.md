# Cost

Monthly budget: **30 USD** (AWS Budgets `ai-rag-monthly`). Alerts go to the `ai-rag-alerts` SNS topic; the subscribed email is confirmed.

Figures below are estimates for us-east-1 at the sizes in this repo. Check Cost Explorer for actuals.

| Stack | What costs money | Estimate / month |
|---|---|---|
| AiRagFoundation | S3 (data, evals, audit, traces), SNS, Budgets, IAM and OIDC (free) | about 1 USD |
| AiRagSearch | OpenSearch domain (dominant cost) | about 55 USD while running |
| AiRagAuth | Cognito (free tier covers 30 users) | about 0 USD |
| AiRagGuardrails | Bedrock Guardrails (billed per use, nothing idle) | about 0 USD idle |

**Running everything keeps the account above the 30 USD budget, so AiRagSearch is only up while a project needs it.**
Idle (search destroyed): roughly 1 to 5 USD a month, mostly S3 storage.

## Idle mode

Destroy the search stack when no project is using it. Always pass the context flags, or the Budget stack resource will try to replace itself and fail:

```bash
CTX=(-c githubUser=Lopukhovych -c alertEmail=<your-email> -c monthlyBudgetUsd=30 \
     -c 'githubImmutableSubjects={"ai-rag-data":"<owner@id/ai-rag-data@id>","ai-rag-infra":"<owner@id/ai-rag-infra@id>"}')
uv run cdk destroy AiRagSearch "${CTX[@]}"
```

Bring it back with `uv run cdk deploy AiRagSearch "${CTX[@]}"`, then re-index the corpus.

## Teardown (everything)

1. `cdk destroy AiRagSearch AiRagGuardrails AiRagAuth` with the flags above.
2. `cdk destroy AiRagFoundation`. The data, evals and audit buckets are retained on purpose, so they stay behind.
3. The audit bucket has Object Lock (governance, 30 days): objects stay until the retention ends or are removed with a bypass-governance delete by a principal that has the permission.
4. Empty and delete the retained buckets by hand once you are sure, then delete the CDK bootstrap stack if the account is no longer used.

## Budget alert

Budget `ai-rag-monthly` is 30 USD. The alert email was confirmed on the SNS topic `ai-rag-alerts`. Screenshot: add `docs/budget.png` from the AWS Budgets console.
