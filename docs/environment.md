<!-- Batch 0 — environment inspection and constraints -->
# AgriFlow Development Environment Report

**Inspection date:** 2026-12-02
**Environment:** Manus Sandbox
**Operating system:** Linux on aarch64

## System resources

| Resource | Result |
|---|---|
| Python | 3.12.3 |
| Available storage | Approximately 39 GB |
| Memory | 7.8 GiB total; approximately 6.5 GiB available at inspection |
| Swap | Not configured |

## Available tools

| Tool | Status |
|---|---|
| Python 3 | Available at `/usr/bin/python3` |
| Git | Available, version 2.43.0 |
| Docker | Not installed |
| Docker Compose | Not available because Docker is not installed |
| Terraform | Not installed |
| AWS CLI | Not installed |
| PostgreSQL client (`psql`) | Not installed |

## Git configuration

The global Git identity is configured:

- Name: `Wickliffo`
- Email: `147237416+Wickliffo@users.noreply.github.com`

No default branch setting was detected during the initial inspection.

## AWS access

The AWS CLI is not currently installed, so AWS identity could not be checked. No AWS infrastructure work should begin until the AWS CLI and account-access approach are explicitly configured.

## Existing project state

No existing AgriFlow project directory was found under `/home/ubuntu` during the initial inspection. Existing home-directory configuration, browser data, skills, and other environment directories were left untouched.

The initial project directory has been established at:

```text
/home/ubuntu/AgriFlow
```

Only this environment report has been created so far. Application source code, infrastructure, credentials, and dependencies have not been added.

## Limitations and next prerequisites

The local MVP requires Docker and Docker Compose for the planned PostgreSQL-based workflow. Before Batch 3, Docker must either be installed in this environment or an approved PostgreSQL execution alternative must be selected. Terraform and the AWS CLI are not required for Level 1, but they will be required before Batches 11–14.

The next batch is **Batch 1 — Repository architecture and Git foundation**. It should create the repository structure and project metadata without installing cloud tooling prematurely.

## User-provided local laptop profile

The following profile was supplied separately from the Manus Sandbox inspection and describes the user's local Ubuntu computer. It is recorded for planning only; files and services on that computer were not modified by this session.

| Resource | Result |
|---|---|
| Operating system | Ubuntu 26.04.1 LTS |
| Kernel | 7.0.0-44-generic |
| Architecture | x86_64 |
| CPU | Intel Core i5-8365U, 4 cores / 8 threads |
| Memory | 7.1 GiB total; approximately 1.3 GiB available at inspection |
| Swap | 7.5 GiB total; approximately 4.9 GiB available |
| Root storage | 233 GB total; approximately 125 GB available |
| Python | 3.14.4; Python 3.12.13 also available |
| Git | 2.53.0 |
| uv | 0.11.8 |
| Docker | Installed, daemon inactive during inspection |
| Docker group | User is a member of the `docker` group |
| GitHub CLI | 2.46.0 |
| VS Code | 1.143.1 |
| curl | 8.18.0 |
| OpenSSL | 3.5.5 |
| jq | 1.8.1 |
| Make | 4.4.1 |
| Network | GitHub DNS and HTTPS connectivity verified |

Docker is installed locally but was not running when inspected. Before using Docker Compose on that computer, start the Docker service and verify `docker info`. The provided output did not establish AWS CLI or Terraform availability, so those tools should be checked explicitly before Level 2.

The local laptop has limited available memory at the time of inspection. Running Docker, PostgreSQL, the API, and the worker together may require stopping unrelated services or reducing resource usage. This is an operational consideration for later batches, not a reason to expand the project scope.
