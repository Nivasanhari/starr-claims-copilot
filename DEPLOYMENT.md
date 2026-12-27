# Public demo deployment and verification

No paid resources have been provisioned. Obtain budget and deployment approval before creating a host or exposing the service. This runbook covers the synthetic hackathon demo through January 31, 2027. Core decision submission stays disabled.

## Mumbai host and budget

Use one Linux general-purpose Amazon Lightsail VM with public IPv4 in [Asia Pacific (Mumbai), ap-south-1](https://docs.aws.amazon.com/lightsail/latest/userguide/understanding-regions-and-availability-zones-in-amazon-lightsail.html). A single persistent host fits the SQLite queue. The Python image includes Tesseract. A separate [CPU-only Ollama container](https://docs.ollama.com/docker) loads the quantised Qwen model from a persistent volume. No GPU is assumed.

| Plan | RAM | vCPUs | SSD | Mumbai transfer allowance | Monthly USD | Approx. Dec 27 to Jan 31 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Recommended for OCR and occasional Qwen requests | 16 GB | 4 | 320 GB | 3 TB | $84 | $98 |
| Lower-cost sequential demo | 8 GB | 2 | 160 GB | 2.5 TB | $44 | $51–52 |

[AWS bundle pricing](https://aws.amazon.com/lightsail/pricing/) halves the listed transfer allowance for Mumbai. [Hourly billing](https://aws.amazon.com/lightsail/faq/) has a monthly cap. The estimates use one full January plus roughly five December days at 5/30 of the monthly price. Confirm current rates before ordering. Taxes, domain registration, optional snapshots, excess traffic and currency conversion are extra. No free-tier discount is assumed.

The smaller instance leaves less CPU and memory for concurrent rendering and inference. These are sizing estimates, not measured VM performance. Keep one application worker, one loaded model and one inference at a time. Reserve space for model weights, images and claim files. At the configured 48 MiB maximum, 1,000 retained claims can occupy about 47 GiB before database files and backups. Monitor disk, memory, CPU burst capacity, queue delays and model timeouts.

## After authorisation

1. Use a Mumbai Linux VM with Docker Engine, Docker Compose v2, Nginx and a stable address. Point a controlled DNS name at the address. Allow HTTPS and restrict SSH to the admin network. Allow port 80 only if required by the chosen certificate challenge. Keep 8000 and 11434 private. Obtain a certificate and configure renewal and Nginx reloads.
2. Clone the public repository and check out the approved commit. Place only the three supplied policy PDFs privately in `data/policies/` with read access for container UID 10001. Keep the entire claims pack and gold file off the public host. Use encrypted India-based storage and backups. The supplied SOAP service and arbitrary file origins have unverified residency. Use only synthetic records. Restrict egress to approved document sources, the sandbox and required infrastructure, including DNS. Do not expose an instance role or host metadata to the application.
3. Run `umask 077` and copy `.env.example` to a new private `.env`. Set `PUBLIC_BASE_URL` to the exact HTTPS origin without a path. Enter the supplied sandbox credentials and assign distinct ASCII officer passwords in the single-quoted JSON object `OFFICER_USERS`. Set `ENABLE_EVAL=1` and leave `ENABLE_SOAP_WRITES=0`. The override enforces these two flags and selects the internal Ollama hostname. Avoid printing the resolved configuration or logging signed URLs.
4. Start the private model service and application from the repository root on the approved host. Record the image digests before rollout and reuse the tested versions on redeploy.

```sh
export COMPOSE_FILE=compose.yaml:compose.deploy.yaml
docker compose config --quiet
docker compose build claims
docker compose up -d ollama
docker compose exec ollama ollama pull qwen3:4b-instruct-2507-q4_K_M
docker compose exec ollama ollama list
docker compose up -d claims
docker compose ps
docker compose exec claims tesseract --version
docker compose exec claims python -c "from app.rag import POLICIES, retrieve_policy; assert all('5.1' in retrieve_policy(p) for p in POLICIES)"
curl --fail http://127.0.0.1:8000/health
```

5. Install [the Nginx template](deploy/claims.conf) in the host's HTTP configuration directory after replacing every `claims.example.org` with the DNS name and confirming certificate paths. Keep the default server separate. Run `sudo nginx -t` and then `sudo systemctl reload nginx`. The template limits POST volume, hides legacy routes and API docs, blocks sync and suppresses request logs containing bearer URLs. Configure separate redacted health and resource alerts. The application also enforces officer authentication and disables writes.
6. Test login in a private browser window. Check the queue, page rendering and model-backed clause explanation with a disposable synthetic case. Verify no core sync option appears. Use separate claim IDs and bills for manual testing and evaluation to avoid contaminating cross-claim checks.

## Public smoke tests

Run from outside the VM using the project's Python environment with Requests installed. Substitute the real HTTPS origin. Both modes perform a health check, verify anonymous officer access is denied, check public docs are blocked, verify malformed input is rejected and enqueue one evaluator job. Polling stays on the supplied origin and allows up to 180 seconds. No officer decision or SOAP submission route is invoked.

```sh
python scripts/smoke_eval.py https://claims.example.org
python scripts/smoke_eval.py https://claims.example.org --payable < /private/smoke-case.json
```

The first test downloads a [public W3C dummy PDF](https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf) with a synthetic placeholder policy. It expects a ready query with zero payable. Permit that source for testing. This check can pass during a policy outage.

The second test requires a private evaluator request JSON matching the README schema. Use an authorised, complete and payable synthetic case, a valid sandbox policy, a unique claim ID and short-lived HTTPS URLs for its documents. Keep the file outside Git. Use the same ID for a retry of the same documents. The test requires positive payment, populated fields and no flags. Check the expected amount separately against the reviewed bill. Never post private documents or credentials to a public repository.

Both tests must pass before sharing the public link. Verify results survive an application restart and check the first live queue after restart. Monitor HTTPS availability, expiry, disk and queue health through the review period. If unhealthy, close public intake, retain the persistent volumes, restore the last verified image and repeat smoke tests. Avoid `down -v`. At the end of the approved period arrange retention, deletion and resource release with the owner.
