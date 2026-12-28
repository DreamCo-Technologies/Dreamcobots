# DreamCo CI/CD Handbook

This handbook adapts the CI/CD learning path supplied by the user into DreamCo's existing GitHub-first, evidence-gated operating model. It is an original implementation guide, not a copy of the referenced article. The article's useful teaching sequence—CI, staging delivery, production deployment, tests, containers, credentials, and release controls—is retained while unsafe or unverified assumptions are corrected.

## 1. The three delivery concepts

| Practice | What it guarantees | Human gate |
|---|---|---|
| Continuous Integration (CI) | Every proposed change is checked in an isolated runner: dependencies, tests, lint/type checks, security checks, build, and required contracts | Pull-request review and required checks still govern merge |
| Continuous Delivery | A verified revision is packaged and made deployable; it can be deployed to a staging environment for acceptance testing | A designated reviewer approves production promotion |
| Continuous Deployment | A verified, approved release is automatically deployed to production | No per-deployment human click after the release policy has authorized it |

CI, Continuous Delivery, and Continuous Deployment are related but not interchangeable. A green workflow is evidence for that workflow run and commit; it is not proof that the deployed service is healthy or that a pull request is approved.

## 2. DreamCo's recommended promotion path

1. **Feature branch** — implement one bounded change; add or update tests and documentation.
2. **Pull request to the protected integration branch** — run deterministic checks, security scans, workflow validation, and relevant regression suites.
3. **Review and merge** — require passing checks, a human review where configured, no unresolved blocking review threads, and no merge conflict.
4. **Staging delivery** — package the exact merged commit, publish immutable artifacts, deploy only to a configured staging target, and run smoke/integration checks.
5. **Release candidate** — verify provenance, artifact digest, SBOM/security policy, migration compatibility, rollback plan, and release notes.
6. **Production promotion** — require the protected production Environment approval and deploy the same immutable artifact that passed staging.
7. **Post-deploy verification** — health checks, error/latency signals, synthetic checks, and a bounded observation window. Roll back or halt promotion when health gates fail.
8. **Evidence closeout** — retain run URL, commit SHA, artifact digest, test reports, deployment result, approver, and rollback outcome.

Do not assume a `staging` branch exists or create one just to imitate a tutorial. DreamCo should use its actual protected branch policy and GitHub Environments. If a dedicated staging branch is deliberately adopted later, document its merge direction and protection rules first.

## 3. CI workflow responsibilities

A pull-request CI workflow should:

- Trigger on pull requests to the protected integration branch and on pushes to that branch.
- Check out the exact commit under test.
- Set up the repository's supported runtime version from its version file or documented matrix.
- Install reproducibly with the lockfile (for Node projects, normally `npm ci`; do not use `npm install --force` to conceal dependency conflicts).
- Run formatting/lint, type checks, unit tests, integration tests, repository contract tests, and build checks that actually exist.
- Run dependency and secret scanning; generate an SBOM when supported.
- Upload useful test/build reports as artifacts with bounded retention.
- Publish a concise job summary with commit, commands, outcomes, and links to evidence.
- Use explicit least-privilege `permissions`, timeouts, concurrency cancellation for superseded PR runs, and pinned third-party Actions revisions according to repository policy.

Keep jobs separate when their inputs and responsibilities are meaningfully independent. Use `needs:` to make build, package, and deploy jobs depend on successful verification. Do not create parallel jobs that race to mutate shared state.

## 4. Delivery and deployment workflow responsibilities

Separate the stages even if they share one workflow file:

- **Verify:** rerun or consume trusted CI evidence for the exact commit.
- **Package:** build once; tag with the commit SHA and record the immutable image/artifact digest. Never deploy a mutable `latest` tag as the sole identity.
- **Publish:** publish only to an approved registry with scoped credentials.
- **Stage:** deploy the immutable digest to a protected staging Environment; run smoke tests and integration checks against the deployed URL.
- **Approve:** require the configured GitHub Environment reviewer(s) for production.
- **Promote:** deploy the same digest to production; do not rebuild different bytes after staging approval.
- **Observe:** check health and error budgets; stop or roll back on failed post-deploy checks.

A `release: published` event can be one production trigger, but the workflow must validate the release tag, target commit, artifact provenance, and protected-environment policy. A release event by itself is not sufficient proof that a release is safe.

## 5. Containers: optional, reproducible, and secure

Use Docker when a service needs a portable runtime image. It is not a requirement for every Python, data, static, or local-first DreamCo workflow.

For a Node.js service:
- Commit the lockfile and use `npm ci` in the image build.
- Prefer a supported, maintained Node LTS base image; pin by digest for high-assurance production builds.
- Use a multi-stage build where it reduces the final image.
- Run as a non-root user; set a health check where appropriate.
- Add a `.dockerignore` so credentials, local caches, test artifacts, and unrelated files never enter the image.
- Scan the image and produce an SBOM before release.
- Tag with a commit SHA and retain the registry digest.

Never pass a registry password as a command-line argument. Use the registry login action or `docker login --password-stdin` with a narrowly scoped secret. Never put credentials in a Dockerfile, build argument, workflow log, or browser bundle.

## 6. Cloud deployment and identity

The tutorial demonstrates Google Cloud Run, but DreamCo must not silently adopt Google Cloud, Docker Hub, create a billing account, or incur cloud costs as part of this handbook.

If Cloud Run is explicitly selected for a service:
- Prefer GitHub Actions Workload Identity Federation (OIDC) over a long-lived downloaded service-account JSON key.
- Grant only the roles needed for the exact service and project; avoid broad project-wide administration roles.
- Enable required APIs as a one-time infrastructure/bootstrap operation, not on every deployment run.
- Separate staging and production services/projects where appropriate.
- Put production behind a protected GitHub Environment and approval.
- Define budget alerts, quotas, region, data handling, and rollback before enabling paid resources.

The same principles apply to any other deployment target: explicit ownership, minimal identity, immutable artifacts, environment separation, cost controls, and verifiable rollback.

## 7. Secrets, permissions, and supply-chain controls

- Store deployment credentials only in GitHub Actions secrets or use OIDC federation where supported.
- Keep non-sensitive configuration in repository/environment variables.
- Never print secrets, dump credential JSON, or store tokens in source, artifacts, issues, or logs.
- Set workflow-level permissions to read-only by default; elevate only the job that needs a narrowly scoped write.
- Do not run untrusted pull-request code with privileged secrets or write tokens. Avoid privileged `pull_request_target` patterns that check out and execute untrusted PR code.
- For public repositories, `pull_request_target` is blocked by default unless an applicable Actions event policy explicitly allows it. Prefer `pull_request` for patch auditing: check out the trusted default branch only, treat the PR diff as data, and guard write steps to same-repository PRs; fork PRs receive a read-only token.
- Pin external Actions to reviewed immutable commit SHAs and automate update review.
- Use protected branches, required status checks, CODEOWNERS/reviews, dependency review, secret scanning, and artifact attestations where available.
- Treat third-party workflow actions and downloaded build tools as supply-chain dependencies.

## 8. Node.js learning lab (optional example)

A small Express API can teach the mechanics without changing DreamCo's production stack:

```bash
node --version
npm --version
npm ci
npm test
npm run build --if-present
npm start
```

Use Jest for unit tests and Supertest for HTTP endpoint tests. A useful test suite covers successful requests, validation failures, authorization boundaries, malformed input, and error responses. Bind the server to the platform-provided `PORT` and avoid hardcoding a deployment port.

A simple Dockerfile is a teaching artifact only; adapt its Node version, build steps, health check, non-root user, and production dependencies to the actual app before using it.

## 9. Release and rollback checklist

Before production:
- [ ] PR merged through the protected review process.
- [ ] Required CI checks passed on the exact commit.
- [ ] No unresolved critical/high security finding without an approved exception.
- [ ] Artifact digest and provenance recorded.
- [ ] Staging deployment and smoke/integration checks passed.
- [ ] Database/schema changes are backward compatible or have a tested migration plan.
- [ ] Production Environment approval recorded.
- [ ] Rollback artifact and operator instructions are available.
- [ ] Monitoring and post-deploy health checks are ready.

After production:
- [ ] Verify service health and user-facing critical paths.
- [ ] Record deployed commit and artifact digest.
- [ ] Check logs, error rates, latency, and resource saturation.
- [ ] Roll back or halt rollout if the agreed health threshold fails.
- [ ] Attach the evidence and close the release record.

## 10. What the Actions page should show

The Actions page should make the delivery lifecycle observable without pretending that a button has executed a workflow:

- Workflow inventory, triggers, latest run, commit SHA, and direct run link.
- CI / staging delivery / production deployment stage and dependency chain.
- Static workflow validation separately from live run evidence.
- Test, build, security, SBOM, artifact, smoke-test, and deployment evidence.
- Environment protection and approval state (or `unknown` if not available).
- Failure classification, owner, recovery steps, retry limits, and rollback path.
- Release history and immutable artifact digests.
- Clear distinction between planned, configured, authorized, executed, verified, and production-verified.

The existing DreamCo Actions Control Plane remains authoritative for its configured scans. This handbook is educational and architectural guidance; it does not assert that a staging target, Docker registry, Google Cloud project, or production deployment is configured.

## 11. Learning sequence

1. Learn Git branches, pull requests, reviews, and required status checks.
2. Build a small Node.js API and write Jest/Supertest tests.
3. Create a CI workflow that tests pull requests.
4. Package the service into a secure Docker image (optional).
5. Publish an immutable artifact to an approved registry (optional).
6. Deploy to a staging Environment and run smoke tests.
7. Add protected production approval and same-digest promotion.
8. Add observability, rollback drills, and evidence retention.

Useful primary references:
- [GitHub Actions documentation](https://docs.github.com/actions)
- [GitHub Actions security hardening](https://docs.github.com/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions)
- [GitHub Environments](https://docs.github.com/actions/deployment/targeting-different-environments/using-environments-for-deployment)
- [GitHub artifact attestations](https://docs.github.com/actions/security-for-github-actions/using-artifact-attestations)
- [Docker build best practices](https://docs.docker.com/build/building/best-practices/)
- [Google Cloud Run deployment from GitHub](https://cloud.google.com/run/docs/continuous-deployment-with-github-actions) (only if Cloud Run is selected)
