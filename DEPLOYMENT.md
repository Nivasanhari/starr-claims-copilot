# Deploy on Amazon Linux 2023 in Mumbai

Use this runbook for the existing 2 GB, 2 vCPU, 60 GB Lightsail host with Docker and Compose already installed. The [Lightsail SSH username](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-ssh-using-terminal.html) is normally `ec2-user`. The tested image is Linux x86-64. The host runs Amazon Linux. The Dockerfile intentionally uses Debian packages inside its Python image. No Docker reinstall, account upgrade, extra instance or model subscription is needed to run the evaluator.

**Production configuration.** The public evaluator runs on AWS Lightsail in Mumbai (`ap-south-1`). Production uses Qwen2.5 0.5B Instruct via the Ollama override. One claims worker handles a sequential job queue and stores SQLite and uploads on the existing named volume. OCR and previews share a lock. The evaluator bypasses inference. Bedrock remains inactive pending new-account verification. SOAP writes are disabled and live writes remain unverified. Use synthetic claims only.

**Production verification.** All 32 regression tests passed, and the public evaluator smoke test passed. A live LLM request took 6.55 seconds and correctly retrieved Clause 4.1. Minimum available host memory during stress testing was 494.1 MiB. Ollama showed memory-limit pressure. Track the Ollama cgroup peak and memory events separately from host available memory. The [six gold-set decision discrepancies](README.md#evidence-for-all-six-decision-mismatches) remain open. See the [AI usage log](README.md#ai-usage-log).

## 1. Transfer from Windows

Run these commands in PowerShell in the project directory. Use your existing Lightsail key and replace the IP address. Compare the SSH fingerprint with the instance console before accepting it. Restrict SSH to your address. Check for earlier installations and port conflicts first. If another claims deployment is running, preserve its project name, volume and private configuration before switching. Do not start two workers on the same database.

```powershell
$vm = 'ec2-user@YOUR_PUBLIC_IP'
$key = 'C:\path\to\LightsailDefaultKey-ap-south-1.pem'
ssh.exe -i $key $vm 'cat /etc/os-release && uname -m && free -h && df -h / && sudo ss -lntp && sudo docker ps'
```

A ready-to-transfer archive is available locally at `runtime/starr-lightsail.tar.gz`. Recreate it from the checkout if needed. It excludes the environment file, credentials, policies, synthetic pack, local state and Git history.

```powershell
New-Item -ItemType Directory -Force runtime | Out-Null
$sourceFiles = @(Get-ChildItem app,tests -File -Filter '*.py' | ForEach-Object { Resolve-Path -Relative $_.FullName })
tar.exe -czf runtime/starr-lightsail.tar.gz Dockerfile .dockerignore .env.example compose.yaml compose.deploy.yaml compose.ollama.yaml deploy/compose.memory.yaml scripts/ollama_memory.py requirements-runtime.txt app/workbench.html deploy/claims.sh deploy/http.conf deploy/claims.conf scripts/smoke_eval.py DEPLOYMENT.md @sourceFiles
if ($LASTEXITCODE -ne 0) { throw 'Packaging failed' }
```

Copy the archive and the three authorised policy documents privately. The SSH key stays on Windows. No claim data or labels are required on the server.

```powershell
ssh.exe -i $key $vm 'mkdir -p ~/starr/data/policies && chmod 700 ~/starr'
scp.exe -i $key runtime/starr-lightsail.tar.gz "${vm}:starr/"
scp.exe -i $key data/policies/smart_policy_wording.pdf data/policies/family_policy_wording.pdf data/policies/senior_policy_wording.pdf "${vm}:starr/data/policies/"
ssh.exe -i $key $vm
```

## 2. Configure the existing server

Run in the SSH Bash session. Stop on errors. The helper checks for the installed Compose v2 plugin or standalone binary, using sudo when needed. It selects the base and production Compose files with the existing project name. Pass `--ollama` to include the production model service. No Docker group change is needed.

```bash
cd ~/starr
tar -xzf starr-lightsail.tar.gz
chmod 755 data data/policies
chmod 644 data/policies/*_policy_wording.pdf
sudo install -d -o 10001 -g 10001 -m 0700 .bedrock
umask 077
test -e .env || cp .env.example .env
chmod 600 .env
vi .env
```

For the first setup enter the following values, replacing the placeholders privately. Use the supplied sandbox credentials, a unique officer password and an existing DNS name. Set the HTTPS origin without a trailing path. If you have no domain, use `http://127.0.0.1:8000` temporarily and access the service through an SSH tunnel only. Never enter passwords over public HTTP.

```dotenv
PUBLIC_BASE_URL=https://claims.example.org
ENABLE_EVAL=1
ENABLE_SOAP_WRITES=0
SOAP_USERNAME='REPLACE_PRIVATELY'
SOAP_PASSWORD='REPLACE_PRIVATELY'
OFFICER_USERS='{"officer1":"REPLACE_WITH_UNIQUE_PASSWORD"}'
BEDROCK_ACCESS_VERIFIED=0
BEDROCK_CREDITS_VERIFIED=0
```

Do not put a Bedrock key in this file. The only key path the container reads is `/run/secrets/bedrock/token`. Do not print the full resolved Compose config. It contains the private credentials.

## 3. Build, start and check

Build before accepting traffic because build-time memory is outside the container limits. Use the wrapper rather than plain Compose to keep resource limits, storage and the write block in effect.

```bash
cd ~/starr
bash deploy/claims.sh --ollama version
bash deploy/claims.sh --ollama config --quiet
bash deploy/claims.sh --ollama config --services
bash deploy/claims.sh --ollama build claims
bash deploy/claims.sh --ollama up -d --no-build --wait --wait-timeout 120
bash deploy/claims.sh --ollama exec -T ollama ollama pull qwen2.5:0.5b-instruct
bash deploy/claims.sh --ollama ps
curl -fsS http://127.0.0.1:8000/health
bash deploy/claims.sh --ollama exec -T claims tesseract --version
bash deploy/claims.sh --ollama exec -T claims python -c "from app.rag import POLICIES, retrieve_policy; assert all('5.1' in retrieve_policy(p) for p in POLICIES)"
bash deploy/claims.sh --ollama exec -T claims python -c "from app.llm import provider; import os; assert provider()=='ollama' and os.environ['ENABLE_SOAP_WRITES']=='0'"
sudo docker stats --no-stream
df -h /
```

Expect `claims` and `ollama`, a healthy response, a loopback binding and successful assertions. If the host's SELinux policy is enforcing, check any denied volume or proxy access with the host administrator. Keep security enforcement in place. [Amazon Linux SELinux defaults](https://docs.aws.amazon.com/linux/al2023/ug/selinux.html) may differ on hardened systems.

For a private browser check, run `ssh.exe -i $key -L 8000:127.0.0.1:8000 -N $vm` from another PowerShell terminal. Open `http://127.0.0.1:8000/officer` on Windows. When the origin changes, update `.env` and run `bash deploy/claims.sh --ollama up -d --no-build --wait` again with both services.

## 4. HTTPS and public evaluator

Skip this section for a private demo. Use an existing domain with an A record pointing at the current public IPv4 address. Remove stale IPv6 DNS records if no IPv6 listener exists. A stop/start can change the public IP. Allow inbound TCP 443 and 80 for certificate validation, restrict SSH and keep 8000 and 11434 closed. Do not purchase a domain or add paid services. These commands assume ports 80 and 443 are free or already owned by this Nginx installation.

The following uses the Amazon Linux Nginx package and the [Certbot Docker image](https://eff-certbot.readthedocs.io/en/stable/install.html) as a one-shot webroot client. Supply your hostname and certificate contact email. Only the ACME challenge is served over HTTP.

```bash
cd ~/starr
domain=claims.example.org
email=admin@example.org
sudo dnf install -y nginx
sudo install -d -m 0755 /usr/share/nginx/html/.well-known/acme-challenge
sed "s/claims\.example\.org/$domain/g" deploy/http.conf | sudo tee /etc/nginx/conf.d/starr-http.conf >/dev/null
sudo nginx -t && sudo systemctl enable --now nginx && sudo systemctl reload nginx
sudo docker run --rm -it -v /etc/letsencrypt:/etc/letsencrypt -v /var/lib/letsencrypt:/var/lib/letsencrypt -v /usr/share/nginx/html:/webroot certbot/certbot certonly --webroot -w /webroot --cert-name "$domain" -d "$domain" --email "$email"
sed "s/claims\.example\.org/$domain/g" deploy/claims.conf | sudo tee /etc/nginx/conf.d/starr.conf >/dev/null
sudo nginx -t && sudo systemctl reload nginx
curl -fsS "https://$domain/health"
```

Confirm the certificate was issued before installing the TLS configuration. The proxy allows evaluator polling, health and authenticated officer routes, limits uploads, blocks core sync and hides API documentation. Keep the status URLs private. Limit egress to the approved storage origins, sandbox and required infrastructure, and to Mumbai Bedrock only when authorised. The SOAP sandbox and document origins do not establish India-only residency.

Monitor certificate expiry. The following is manual renewal for this certificate, with no additional background container. Replace the domain again after reconnecting.

```bash
sudo docker run --rm -v /etc/letsencrypt:/etc/letsencrypt -v /var/lib/letsencrypt:/var/lib/letsencrypt -v /usr/share/nginx/html:/webroot certbot/certbot renew --cert-name "$domain" --quiet && sudo nginx -t && sudo systemctl reload nginx
```

## 5. Optional Bedrock verification, with no subscription or inference

This section is optional for the evaluator. The application does **not** inspect your billing account. Both switches are operator confirmations. A key alone cannot activate inference. Never run a trial invocation to discover eligibility. [First invocation can initiate a Marketplace subscription](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html).

AWS lists [Claude Haiku 5.5](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-haiku-5-5.html) as a third-party Marketplace product, ID `prod-6cyn7tgqazjhu`. The [India profile](https://aws.amazon.com/about-aws/whats-new/2026/12/bedrock-claude-haiku-india-cris/) runs within Mumbai and Hyderabad. The application fixes `bedrock-runtime.ap-south-1.amazonaws.com` and `in.anthropic.claude-haiku-5-5`. There is no fallback to a different model or geography.

Use an **already configured** AWS CLI v2 session for the same account on your workstation. These read-only commands check [availability](https://docs.aws.amazon.com/cli/latest/reference/bedrock/get-foundation-model-availability.html) and [inference profile metadata](https://docs.aws.amazon.com/cli/latest/reference/bedrock/get-inference-profile.html). Do not put AWS account access keys on the VM.

```text
aws bedrock get-foundation-model-availability --region ap-south-1 --model-id anthropic.claude-haiku-5-5 --no-cli-pager
aws bedrock get-inference-profile --region ap-south-1 --inference-profile-identifier in.anthropic.claude-haiku-5-5 --query "{status:status,destinations:models[].modelArn}" --no-cli-pager
```

1. Require an existing agreement with status `AVAILABLE`, authorization `AUTHORIZED`, entitlement and region `AVAILABLE`, an `ACTIVE` profile and only Mumbai and Hyderabad destinations. Confirm that the key's existing principal can invoke the [profile and both regional model resources](https://docs.aws.amazon.com/bedrock/latest/userguide/geographic-cross-region-inference.html). Use a restricted identity without Marketplace subscription permissions. Metadata checks alone do not prove runtime IAM access.
2. In AWS Billing and Cost Management → Credits → credit details, check [applicable products, balance, active status and expiry](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/credit-details-reference.html). [Standard promotional terms](https://aws.amazon.com/awscredits/) generally exclude AWS Marketplace unless specifically authorised. Require explicit coverage of this Anthropic Marketplace charge under the actual grant, including the remaining balance and billing period. A generic Amazon Bedrock entry is insufficient. If ambiguous, obtain confirmation from AWS Billing or the credit issuer.
3. Stop here if either check fails, AWS requests an upgrade, subscription, approval or paid activation, or coverage is uncertain. Leave both switches at zero. No live access or account-specific eligibility was verified during development.

### Only after both checks and separate permission to incur metered usage

The VM can stay in policy-only mode indefinitely. Credit balance and net billing cannot be guaranteed by a token limit. If absolutely no charge is permitted, leave the switches off. Review [Bedrock prices](https://aws.amazon.com/bedrock/pricing/) for the source region first. One officer explanation may make one request, with no automatic retry, a 16,000-character input guard and at most 96 output tokens. Chat and evaluator requests use zero model calls. Prompts for ranking contain only selected policy text and clause identifiers. Even these can reveal the kind of rule being reviewed.

For an authorised demo, use an **existing** restricted principal in the [Bedrock console](https://docs.aws.amazon.com/bedrock/latest/userguide/api-keys.html) in Mumbai. Generate only a short-term Bedrock key. Its lifetime is at most 12 hours or the remaining session, whichever is shorter. Do not create long-term credentials. In the VM Bash session store the key without putting it into command history, the archive or Docker environment.

```bash
cd ~/starr
sudo -v
read -rs -p 'Short-lived Mumbai Bedrock token: ' token
printf '\n'
printf '%s' "$token" | sudo tee .bedrock/token.next >/dev/null
unset token
sudo chown 10001:10001 .bedrock/token.next
sudo chmod 0400 .bedrock/token.next
sudo mv .bedrock/token.next .bedrock/token
nano .env
```

Only now change both verification switches to `1` and run `bash deploy/claims.sh up -d --no-build --force-recreate --wait claims`. The [Converse API with a bearer token](https://docs.aws.amazon.com/bedrock/latest/userguide/api-keys-use.html) is used only when an officer requests policy ranking. The UI identifies the model or says no model was used. On denial, timeout, missing key or expiry, the officer still sees the verified policy wording where available. Rotate by repeating the file replacement after rechecking coverage. To disable immediately, move the token outside the mounted directory, set both switches to zero and recreate the container. No model key is required for normal claim processing.

## 6. Smoke tests and operation

From the Windows checkout, use the existing virtual environment and the real HTTPS hostname. For the positive case place an authorised synthetic evaluator JSON request in a private file **outside the repository** with a valid sandbox policy and a complete payable bill and discharge summary at temporary HTTPS URLs. Avoid bills already associated with a different claim in this database. Keep the same claim ID when repeating the same case.

```powershell
$origin = 'https://claims.example.org'
.\.venv\Scripts\python.exe scripts/smoke_eval.py $origin
Get-Content -Raw 'C:\private\smoke-case.json' | .\.venv\Scripts\python.exe scripts/smoke_eval.py $origin --payable
```

The first test uses a [W3C dummy PDF](https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf) and expects review with zero payable. It does not prove SOAP access. The second expects populated fields, no flags and positive payment. Both check health, access restrictions, validation, polling and cache headers. They do not submit officer decisions. Verify the expected amount, source pages and persistence across a quiet restart. Visit `https://YOUR_HOST/officer` with the configured test credentials. Keep the status URLs private.

Monitor `sudo docker stats --no-stream`, `free -h`, `df -h /` and queue progress. The 48 MiB per-claim cap can still fill a small disk. Close intake before disk exhaustion, preserve the SQLite volume and back up using an approved encrypted India location. If memory is tight, stop concurrent previews or requests first. Do not scale out, upgrade the instance or remove volumes. Keep monitoring through January 31, 2027.

## Production Ollama on the existing 2 GB instance

The base Compose configuration retains Bedrock for rollback. With the production Ollama override, the application and Ollama each have a hard 768 MiB limit with no additional swap, leaving 512 MiB of the nominal 2 GiB for Linux, Docker and other services. Ollama binds only to loopback inside the claims network namespace. Keep port 11434 closed and retain the existing proxy configuration. Only port 8000 has a host mapping. The model cache uses its own volume.

The local model selects or orders source clause IDs. Adjudication supplies the applicable clauses for claim explanations. Displayed wording comes from the policy or its versioned amendment. The small model can rank clauses poorly. A 1,024-token context, conservative 900-byte input budget and 32-token output limit favor short excerpts. Long claim explanations, timeouts and concurrent requests fall back to deterministic citations. Each cold inference reloads the model. Bedrock remains available by switching providers with the existing verification gates.

### Predeployment memory check

Repeat this isolated check on the target after resource or model changes. Use a maintenance window and stop the existing worker after active jobs finish. The test uses synthetic OCR and does not mount the claims database. Docker must expose cgroup v2 memory counters. Compare host available memory before and during the run using `free -m` in a second terminal.

```bash
mem=(docker compose -p starr-memory -f deploy/compose.memory.yaml -f compose.ollama.yaml)
"${mem[@]}" up -d --build
"${mem[@]}" exec -T ollama ollama pull qwen2.5:0.5b-instruct
"${mem[@]}" exec -T -e PYTHONPATH=/srv claims python /tmp/ollama_memory.py
for service in claims ollama; do
    "${mem[@]}" exec -T "$service" cat /sys/fs/cgroup/memory.peak /sys/fs/cgroup/memory.events
done
"${mem[@]}" down
```

Require completed OCR, the expected citation, model unloading, zero OOM events and enough host headroom for nginx and Docker. Peak counters include model download and startup. A synthetic page cannot establish capacity for every scan. If the check fails, restart the existing Bedrock configuration and keep the optional backend disabled.

### Enable and roll back after review

Use the existing production project name and directory. Record the volume name mounted at `/srv/runtime` with `docker inspect` and take the existing SQLite/upload backup with the worker stopped. The helper retains project `starr` and the existing `claims-data` mount in either mode. Use `--ollama` for subsequent production Compose commands while this mode is enabled.

```bash
bash deploy/claims.sh --ollama up -d --build
bash deploy/claims.sh --ollama exec -T ollama ollama pull qwen2.5:0.5b-instruct
bash deploy/claims.sh --ollama ps
```

Verify the volume name matches, health succeeds, existing claims remain visible and an officer explanation contains source citations. To roll back after active jobs finish, run the following. It removes only the optional service container and restores the original claims resource limits and Bedrock selection. Keep named volumes throughout.

```bash
bash deploy/claims.sh --ollama rm -sf ollama
bash deploy/claims.sh up -d --no-build --wait claims
```
