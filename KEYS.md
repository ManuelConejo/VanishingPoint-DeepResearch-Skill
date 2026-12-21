# API keys of the VanishingPoint skill (2026-10-26)

Every key is **optional**: without a key, the source concerned is skipped or degraded **with a receipt**, never "nothing found" (SKILL.md "What we do not do"). No key value is ever displayed, journaled or written into a URL. To know what you are missing: `python3 -I tools/check_keys.py` (offline; prints, per plugin, the active, degraded and skipped sources with the link to obtain each key); `--announce` returns this text only on the first run and when the set changes (fingerprint of the names in `~/.config/vp/keys-state.json`); `--suggest "<angles>"` proposes (at most 2) a missing free source when the `useful_when:` line of its plugin overlaps the question.

## Installing a key (one command)

Run **`python3 -I tools/setup_keys.py <NAME>`** (from the skill directory; `NAME` = the variable in any case or a short name: `openalex`, `ncbi`, `github`, `swh`, `piste`, `openrouter`, `gemini`, `mistral`, `openai`, `s2`, `openaire`, `fred`). Without a name it lists every key (present or absent, what it unlocks) and asks which one to install. It shows where to get the key, asks for the value without echo (PISTE: Client ID, then Client Secret), writes `~/.config/vp/<name in lowercase>.key` (directory 0700, file 0600, atomic) and then checks it **live** with one minimal request per source through the gateway's own code paths, one plain line per source: `Judilibre: OK`, `OpenAlex: key refused — check you copied it whole`, `Légifrance: identifiers accepted but the application is not subscribed to this API (...)`. `--check` re-runs only the live check, `--remove` deletes the file(s) after confirmation; from a script the values come from stdin, one per line. Exit code 0 ok, 1 check failed or key not installed, 2 usage. No value is ever printed or logged.

Manual method (secondary): put the value in the file `~/.config/vp/<name in lowercase>.key` (or the environment variable `NAME`), as below.

## How the skill reads a key (single rule, `tools/code_sources.py` `key(NAME)`, reused by the gateway and by the GitHub token)

1. Environment variable `NAME` (exact name declared by the plugin); non-empty value -> taken (surrounding whitespace removed).
2. Otherwise the file **`~/.config/vp/<name in lowercase>.key`**, exact name, "_key" included: `OPENALEX_KEY` -> `openalex_key.key`, `NCBI_API_KEY` -> `ncbi_api_key.key`, `VP_GITHUB_TOKEN` -> `vp_github_token.key`, `PISTE_CLIENT_ID` -> `piste_client_id.key`.

An empty or unreadable file = absent; `None` = the source does without. Nothing is required, no value is displayed or journaled. There is no other lookup location: on a machine where keys were kept elsewhere, copy them to `~/.config/vp/`.

Exception, the key broker (below): when `VP_KEY_BROKER` is set, `key(NAME)` reads **neither** the variable nor the file; it asks the broker which key names it holds and answers a placeholder (`VPKB.<NAME>.VPKB`, not a secret) or `None`. `VP_CONTACT` is not a key and keeps the rule above.

The GitHub token (`read_token()`) follows this same rule; it is sent only as `Authorization: Bearer` to `api.github.com`, never on a redirect, and refused (never sent) if it is not printable ASCII of at least 8 characters (`credential_invalid`). **Limit it to public repositories**: create a fine-grained token with repository access "Public repositories (read-only)" and no other permission. A token that can see private repositories would let `repo-info` and the commit checks return metadata of private repositories (names, branches, commit dates; never their files, which are read from the raw host without the token).

Today only **`OPENALEX_KEY`** (added as `api_key=` to OpenAlex calls), **`NCBI_API_KEY`** (added as `api_key=` to PubMed E-utilities calls, interval 0.11 s instead of 0.45 s), **`VP_GITHUB_TOKEN`** (GitHub code search) **`SWH_TOKEN`** (Software Heritage, `Authorization: Bearer` to `archive.softwareheritage.org` only, never on a redirect, interval 3 s instead of 6 s) **`FRED_API_KEY`** (v0.4.9, engine `fred`: `api_key=` to `api.stlouisfed.org` only, ALFRED vintage of the eve of T; without key 0 request, `skipped` / `credential_missing`) and the pair **`PISTE_CLIENT_ID` + `PISTE_CLIENT_SECRET`** (v0.4.7, engines `judilibre` and `legifrance`, verified on the live service on 2026-11-04: OAuth client credentials sent in a form body to `oauth.piste.gouv.fr` only, the bearer token to `api.piste.gouv.fr` only, never on a redirect nor in a URL; token cached in `<state>/piste-token.json`, mode 0600, with its expiry; none of this in the run with the PISTE broker below) change a network call; only these are ever suggested by `--suggest`. **A key the provider rejects never breaks a source**: NCBI HTTP 400 "API key invalid" or "API key not wellformed", OpenAlex 401/403, Software Heritage 401/403, FRED 400 whose message names `api_key` (no key-less FRED: the engine is then `skipped` / `key_invalid`, 0 request for the rest of the run; `search-dbnomics` stays), PISTE token request 400/401 or API 401 after one fresh token (no key-less retry: the PISTE engines are then `skipped`; API 403 = `not_subscribed`) -> the call is retried once without the key, the key is dropped for the rest of the run (names only in `<state>/keys-invalid.json`), and every gateway answer carries `key_invalid: ["<NAME>"]` (never the value) for the "Source coverage" block; `check_keys.py` stays offline and does not test keys; `setup_keys.py <NAME> --check` does, live. The contradictor provider keys (`OPENROUTER_API_KEY`, `GEMINI_API_KEY`, ... as named in `tools/config.json`) are read by `tools/contradictor.py` only (contradictor option, never by the gateway) and sent only to that provider's url, as a Bearer header. The others are **declared, with no effect until wired**: `S2_API_KEY`, `OPENAIRE_TOKEN`; `check_keys.py` says so on each line concerned.

## PISTE broker (optional: keep the PISTE pair and token out of the run)

Superseded by the key broker above, which serves the same protocol on its own socket for every key; this standalone service stays supported.

Why: with the pair in `~/.config/vp/` or the environment, anything that runs as the research user (the agent's file reading, a script) can read the pair and the bearer token cached in `<state>/piste-token.json`. The broker `tools/piste_broker.py` (standard library only, self-contained) runs under **another user** that alone holds the pair (its own `~/.config/vp/piste_client_id.key` and `piste_client_secret.key`, or its environment) and keeps the token in memory; it listens on a Unix socket and forwards only the Judilibre and Legifrance calls of `tools/config.json` `piste_broker.routes` (method, host, path; bounded body; no redirect), answering with the HTTP status and body only, never the pair nor the token. Peers whose uid is not allowed are closed.

How:
1. Create a system user without shell and with a private home (e.g. `useradd --system --create-home --home-dir /var/lib/vp-piste --shell /usr/sbin/nologin vp-piste`), move the two key files into its `~/.config/vp/` (owner that user, 0600) and remove every copy the research user can read.
2. Install `tools/piste_broker.py` and `tools/config.json` in a directory owned by root and not writable by either user, then run it as that user, for example under systemd (`User=vp-piste`, `RuntimeDirectory=`): `python3 -I piste_broker.py --socket <dir>/piste.sock --allow-uid <uid of the research user>`. The socket directory must not be writable by the research user.
3. In the research user's environment set `VP_PISTE_BROKER=<dir>/piste.sock` (name in `piste_broker.env`). The gateway then never reads the pair, writes no `piste-token.json`, and gives the same answers, skips (`not_configured` when the broker holds no pair, `key_invalid`, `not_subscribed`) and errors (`rate_limited` on 429, `provider_error` when the broker is unreachable); receipts carry `"via": "broker"`. `check_keys.py` counts the pair as present when the variable is set; `setup_keys.py piste --check` checks through the broker.

## Key broker (optional: keep every key out of the run)

Why: with the keys in `~/.config/vp/` or the environment, anything that runs as the research user can read them: the agent's own file reading, a script, a test that prints a variable (this happened with `OPENALEX_KEY`). The key broker `tools/key_broker.py` (standard library only) runs under **another user** that alone holds the keys and adds them itself to the outgoing requests; the run only ever handles a placeholder.

What it does:
- It reads each key by its own rule: environment variable `NAME`, else `<keys dir>/<name in lowercase>.key`, keys dir = `--keys-dir`, else `$CREDENTIALS_DIRECTORY` (systemd `LoadCredential=`), else its own `~/.config/vp/`. Files are re-read at each request (rotation without restart). Prefer files to `Environment=`: `systemctl show` displays a unit's environment to every local user.
- Its routes are **derived**, never listed twice: the `key` block of every source (`tools/sources/*.py`, read as text with `ast`, never executed: `vars`, `send` = `query:<param>` | `bearer` | `header:<name>`, `hosts`) and one route per contradictor provider of `tools/config.json` `contradictor.providers` (Bearer; POST to the provider's chat path only, GET to its `check_url` or `<base>/models` only). `python3 -I tools/key_broker.py --routes` prints them (names, mode, hosts, held or not; never a value).
- A request is forwarded only if it is HTTPS on port 443, has no userinfo nor fragment, carries at least one placeholder, and each placeholder names a routed key whose hosts contain the **exact** host and sits exactly where that route sends it (whole value of its query parameter, whole `Authorization: Bearer` value, whole value of its header), nowhere else; only the headers of `key_broker.client_headers` may be added; source keys are GET only. Anything else is refused before any upstream request (`refused:<why>`): the broker is not an open proxy.
- No redirect is followed (the 3xx and its `Location` are returned; a keyed `fetch` then fails with `redirect_refused`); answers are asked uncompressed and an encoded answer is refused; sizes and delays are bounded (`tools/config.json` `key_broker`). The answer is the HTTP status, the useful headers (`key_broker.forward_headers`: rate-limit headers, `Retry-After`, `Location`...) and the body, with every form of the key (raw, URL-encoded) replaced by `[key withheld]`; errors are codes and exception type names; the log line carries time, peer uid, key names, host and status, never a URL nor a value. Peers whose uid is not allowed (`SO_PEERCRED`) are closed without an answer.
- It also serves the PISTE broker protocol on the same socket (`key_broker.piste`, the code of `tools/piste_broker.py`, its routes `piste_broker.routes`): one service, one socket, the PISTE pair read by the same rule.

What changes in the run when `VP_KEY_BROKER=<socket>` is set (name in `key_broker.env`); without it nothing changes:
- `key()` / `live_key()` / `read_token()` / `swh_token()` read no key variable nor file; a key the broker does not hold, or a broker that does not answer, is simply absent (skipped / degraded as without a key).
- Every request carrying a placeholder (`fetch` of the sources, `CodeClient` for GitHub and Software Heritage, the contradictor's provider calls, `setup_keys.py --check`) goes through the broker; key-less requests go out directly as before.
- A rejected key behaves as today: the broker returns the provider's status and (masked) body, the run decides (`key_invalid`, one key-less retry where the source has one, `<state>/keys-invalid.json`).
- `check_keys.py` counts a key as present when the broker says it holds it and adds a line `Key broker: <socket> holds <names>` (or "does not answer"); `setup_keys.py NAME --check` checks through the broker; `setup_keys.py NAME` refuses to write a key into the research user's `~/.config/vp/` (exit 2): the broker's administrator installs it; `--remove` still deletes a leftover copy.
- Judilibre and Legifrance use the same socket when `VP_PISTE_BROKER` is not set.

How (Linux, systemd; the exact steps for the reference server are in the deployment notes):
1. Create a system user without shell: `useradd --system --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin vp-keys`.
2. Install `tools/key_broker.py`, `tools/piste_broker.py`, `tools/config.json` and `tools/sources/*.py` (read as text only) in a directory owned by root, not writable by either user, e.g. `/opt/vp-key-broker/tools/`.
3. Put each key in `/etc/vp-key-broker/keys/<name in lowercase>.key` (directory 0700 root, files 0600 root) and pass them with `LoadCredential=` (the service then reads `$CREDENTIALS_DIRECTORY`, private to it).
4. Unit (hardened):
   ```
   [Service]
   User=vp-keys
   Group=vp-keys
   RuntimeDirectory=vp-keys
   RuntimeDirectoryMode=0755
   LoadCredential=openalex_key.key:/etc/vp-key-broker/keys/openalex_key.key
   # ... one LoadCredential= line per key file
   ExecStart=/usr/bin/python3 -I /opt/vp-key-broker/tools/key_broker.py --socket /run/vp-keys/keys.sock --allow-uid 1000
   NoNewPrivileges=yes
   ProtectSystem=strict
   ProtectHome=yes
   PrivateTmp=yes
   PrivateDevices=yes
   ProtectKernelTunables=yes
   ProtectKernelModules=yes
   ProtectControlGroups=yes
   RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
   RestrictNamespaces=yes
   LockPersonality=yes
   MemoryDenyWriteExecute=yes
   SystemCallArchitectures=native
   CapabilityBoundingSet=
   UMask=0077
   Restart=on-failure
   ```
   The socket is created 0666 and filtered by peer uid; its directory (`/run/vp-keys`, owned by `vp-keys`, 0755) must not be writable by the research user. A container reaches it by bind-mounting `/run/vp-keys` (read-only is enough to connect); allow the uid the container's processes have on the host (`--allow-uid`, repeatable).
5. In every launcher of the run, set `VP_KEY_BROKER=/run/vp-keys/keys.sock`, and remove every key variable from the run's environment.
6. Move every key copy the research user can read (`~/.config/vp/*.key` except `vp_contact.key`, environment files, shell profiles) to a root-only backup; check with `python3 -I tools/check_keys.py` (names from the broker) and `python3 -I tools/setup_keys.py <name> --check` (live, through the broker).

Migrating from the PISTE broker: put `piste_client_id.key` and `piste_client_secret.key` among the key broker's credentials, start the key broker, **unset** `VP_PISTE_BROKER` in the launchers (the gateway then uses `VP_KEY_BROKER` for PISTE too; a set `VP_PISTE_BROKER` still wins, so both can run side by side during the switch), check `setup_keys.py piste --check`, then stop and disable the PISTE broker service and remove its user's copy of the pair. `tools/piste_broker.py` stays: the key broker imports it for the PISTE protocol.

## Key table (declared in the ```sources blocks of the plugins, or "keyed" options of their text)

Adding a source with a key: its key spec lives in the source's own file (`tools/sources/<name>.py`, `key`); `check_keys.py` and `setup_keys.py` read it from there. See [CONTRIBUTING.md](CONTRIBUTING.md).


| Variable (exact name) | Plugin(s) | What it opens | Free, conditions | Where to obtain it (checked 2026-10-26) | Delay | Installation |
|---|---|---|---|---|---|---|
| `OPENALEX_KEY` | biology, cs-ai, law, finance | OpenAlex: daily budget x10, 30 req/s instead of 10; without key, 429 possible -> Crossref fallback reported | Free, nominative account (e-mail) | https://openalex.org/signup then Settings -> API key (doc: https://help.openalex.org/how-to-use-the-api/rate-limits-and-authentication ; `openalex.org/settings/api` returns 403 to robots, open it in a browser) | Immediate (activation link by e-mail) | `python3 -I tools/setup_keys.py openalex`; manual: env `OPENALEX_KEY` or `~/.config/vp/openalex_key.key` |
| `VP_GITHUB_TOKEN` | code | GitHub `search/code` and GraphQL (token required by GitHub); core 5,000 req/h instead of 60 (also for the `advisories` command, GitHub Advisory Database, which works anonymously without it, v0.5.7); without token: `{"status":"skipped","reason":"credential_missing"}`, Sourcegraph continues | Free, GitHub account; **read-only** (fine-grained, no write permission, public repositories) | https://github.com/settings/tokens (redirects to login) | Immediate | `python3 -I tools/setup_keys.py github`; manual: env `VP_GITHUB_TOKEN` or `~/.config/vp/vp_github_token.key` |
| `OPENROUTER_API_KEY`, `GEMINI_API_KEY`, `OPENAI_API_KEY`, `MISTRAL_API_KEY` (one per provider of `tools/config.json` `contradictor.providers`; `ollama` has none; a provider you add names its own) | code (contradictor option, `tools/contradictor.py` only) | The `<provider>:<model>` contradictor families through that provider's OpenAI-compatible API; without the key the family is skipped (`credential_missing`); the `openai` (Codex CLI) and `claude` (`claude -p`) families need no key | Paid per call by the provider (about 0.26 USD per contradictor call measured through OpenRouter); account | https://openrouter.ai/settings/keys ; https://aistudio.google.com/apikey ; https://platform.openai.com/api-keys ; https://console.mistral.ai/api-keys | Immediate | `python3 -I tools/setup_keys.py openrouter` (or `gemini`, `openai`, `mistral`); manual: `~/.config/vp/<name in lowercase>.key` or the environment variable |
| `NCBI_API_KEY` | biology | PubMed E-utilities: 10 req/s instead of 3 | Free, NCBI account | NCBI account -> Settings -> "API Key Management" (announcement: https://ncbiinsights.ncbi.nlm.nih.gov/2017/11/02/new-api-keys-for-the-e-utilities/ ; `account.ncbi.nlm.nih.gov` is behind reCAPTCHA for robots) | Immediate | `python3 -I tools/setup_keys.py ncbi`; manual: env `NCBI_API_KEY` or `~/.config/vp/ncbi_api_key.key` |
| `S2_API_KEY` | cs-ai | Semantic Scholar: `/paper/search`, `/bulk` search, snippets (429 almost systematic without key); engine **not wired** | Free by form; 1 req/s at first; data CC BY-NC / ODC-BY, attribution, no redistribution | https://www.semanticscholar.org/product/api (form `#api-key-form`) | Key sent by e-mail, reviewed (delay not announced) | `python3 -I tools/setup_keys.py s2`; manual: env `S2_API_KEY` or `~/.config/vp/s2_api_key.key` |
| `OPENAIRE_TOKEN` | cs-ai | OpenAIRE Graph: 7,200 req/h instead of 60; engine **not wired** | Free, account; token valid 1 h (refresh token) | https://develop.openaire.eu/personal-info then https://develop.openaire.eu/personal-token | Immediate | `python3 -I tools/setup_keys.py openaire`; manual: env `OPENAIRE_TOKEN` or `~/.config/vp/openaire_token.key` |
| `SWH_TOKEN` | code | Software Heritage: 1,200 req/h instead of 120 (observed: 10/min anonymous) | Free, account | https://archive.softwareheritage.org/ -> login, profile -> "API token" tab (**not verifiable**: the site returns "Access Denied" (Anubis) to robots; doc `docs.softwareheritage.org` likewise) | Immediate | `python3 -I tools/setup_keys.py swh`; manual: env `SWH_TOKEN` or `~/.config/vp/swh_token.key` -- sent as Bearer to archive.softwareheritage.org only (interval 3 s instead of 6 s); a rejected token (401/403) is dropped for the run, flag `key_invalid` |
| `PISTE_CLIENT_ID` + `PISTE_CLIENT_SECRET` | law | Judilibre (French Court of Cassation) and the Legifrance API (codes, consolidated laws and decrees, JORF); without the pair: 0 requests, `skipped` / `not_configured`; engines `judilibre`, `legifrance` wired v0.4.7; **`judilibre` verified on the live service on 2026-11-03, `legifrance` not yet** | Free, nominative PISTE registration (OAuth client credentials, token approx. 1 h) | https://piste.gouv.fr/ (**not verifiable**: 503 on 2026-10-26, already noted in `plugins/law.md`) | Account immediate; subscribe the application to the Judilibre and Legifrance APIs (production) and accept their terms, review possible | `python3 -I tools/setup_keys.py piste` (asks both); manual: env `PISTE_CLIENT_ID` / `PISTE_CLIENT_SECRET` or `~/.config/vp/piste_client_id.key` / `piste_client_secret.key` |
| `FRED_API_KEY` | finance | FRED / ALFRED (point-in-time series: values as known on the eve of T); without key: `skipped` / `credential_missing`, 0 request (the API returns 400); rejected key (400 "api_key ... not registered", measured 2026-10-28): `key_invalid`; engine `fred` wired v0.4.9, `setup_keys.py fred` checks it live | Free, FRED account, one key per application | https://fred.stlouisfed.org/docs/api/api_key.html -> https://fredaccount.stlouisfed.org/apikeys | Immediate | `python3 -I tools/setup_keys.py fred`; manual: env `FRED_API_KEY` or `~/.config/vp/fred_api_key.key` |
| `GITLAB_TOKEN` (undeclared option) | code | GitLab.com API (projects; blobs reserved to Premium); no code reads it | Free, account, Free tier | https://gitlab.com/-/user_settings/personal_access_tokens (doc: https://docs.gitlab.com/user/profile/personal_access_tokens/) | Immediate | No effect today; if wired: `~/.config/vp/gitlab_token.key` |
| Banque de France Webstat (option, variable not named) | finance | Webstat: 10,000 calls/day, 401 without key | Account required; free status **not established** | https://webstat.banque-france.fr/ (developer portal `developer.webstat.banque-france.fr`: login reset, **not verifiable**) | Not established | No effect today |
| StackExchange (option, variable not named) | code | 10,000 req/day instead of 300 (not established by reading) | Free, Stack Apps account | https://stackapps.com/apps/oauth/register (**not verifiable** from here: host blocked) | Immediate | No effect today |
| NVD (option, variable not named) | code | NVD API 2.0: 50 req/30 s instead of 5 | Free, activation e-mail | https://nvd.nist.gov/developers/request-an-api-key (page answers, content in JS: form not read) | Activation link by e-mail | No effect today |
| libraries.io (**ruled out**, `technical_block`) | code | -- (ecosyste.ms + deps.dev cover it) | Key mandatory, account | https://libraries.io/api (key on `/account`) | -- | Do not install |

Other keyed options cited in the plugins, never wired nor named: BLS (500/day), BEA, FRASER, UK Companies House, Insee Sirene (finance); EUR-Lex SOAP (law); openFDA (biology); Ai2 Asta (cs-ai, non-commercial licence); IEEE Xplore, Springer (cs-ai, ruled out).

## Without any key: what works (wired engines, from the ```sources blocks)

- **biology**: `search-pubmed` (3 req/s), `search-europepmc`, `search-crossref`, `search-openalex` (shared budget, 429 -> Crossref fallback), `search-clinicaltrials` (ClinicalTrials.gov API v2, registered trials including unpublished ones; `read nct:<id>`), `search-biorxiv` (all Europe PMC preprints), `search-medrxiv` (medRxiv only). Both are keyless. For openRxiv, api.biorxiv.org dates each version (use `read biorxiv:<DOI>` / `medrxiv:<DOI>`); `read`, `citing`, `references` (Europe PMC, OpenCitations, OpenAlex). v0.5.7: `search-opencitations "<DOI>"` (also appended to `citing`/`references`), `search-datacite` (dataset and software DOIs), `search-unpaywall "<DOI>"` (needs an e-mail in `VP_CONTACT`).
- **cs-ai**: `search-openalex`, `search-crossref`, `search-arxiv`, `search-europepmc`, `search-dblp` (dblp SPARQL endpoint; `read dblp:<record key>`), `search-openreview` (API v1+v2 search endpoint; `read openreview:<id>` after a search: abstract, reviews, decision under the barrier), `search-zenodo` (`read zenodo:<id>`), `search-hal-info` (HAL computer science and statistics), `paper-code` (HF Papers), `search-hf-models` / `search-hf-datasets` (Hugging Face Hub, 500 req/5 min; `read hfmodel:` / `hfdataset:` = card at the last commit before T; downloads `as_of: "now"`), `search-standards` (RFC, PEP, W3C; `read rfc:` / `pep:` / `w3c:`; PEP text through GitHub anonymous, 60 req/h), `search-proceedings` (ACL Anthology, PMLR, CVF open access; `read acl:` / `pmlr:` / `cvf:`); same chaining plus `related` (OpenAlex related works). v0.5.7: `search-datacite`, `search-opencitations`, `search-unpaywall` (e-mail in `VP_CONTACT`).
- **code**: `search-code` (Sourcegraph only; GitHub `skipped`), `versions` (PyPI, npm, crates.io + deps.dev), `paper-code` (HF Papers, 500 req/5 min), `provenance` (Software Heritage anonymous, 6 s between calls; 3 s with `SWH_TOKEN`), `vulns` (OSV.dev advisories of a package@version; `read osv:<id>`), `usage` (ecosyste.ms, counts observed now: `as_of: "now"`), `search-hf-models` / `search-hf-datasets` (Hugging Face Hub, same adapter as cs-ai); `code_capsule.py` on a local repository. Stack Exchange: `tos_forbidden` (Acceptable Use Policy), not wired. v0.5.7: `advisories <ecosystem>:<package>[@<version>]` (GitHub Advisory Database, anonymous 60 req/h; `read ghsa:<id>`).
- **law**: `search-eurlex` (Cellar SPARQL, legislation and CJEU case law), `search-administrative-justice` (administrative courts open data, level 2 `page`, 3 s), `search-hal` (law domain), `search-theses-fr` (5 s), `search-hudoc` (ECHR judgments and decisions, level 2 `page`, 3 s), `search-hudoc-feed` (the same through HUDOC's documented RSS search feed, level 2 `page`, 3 s; search only), `search-europarl` (European Parliament adopted texts, 2 s), `search-isidore` (French-speaking humanities, 15 s), `search-openalex`; `read celex:` / `ecli:` / `ja:` / `hal:` / `thesesfr:` / `hudoc:` / `europarl:` / `isidore:` under the date barrier; chaining through OpenAlex/Crossref for DOIs only. With the PISTE pair only: `search-judilibre`, `search-legifrance` (`read judilibre:` / `legi:` / `jorf:`; without the pair: skipped, 0 request). v0.5.7: `search-unpaywall "<DOI>"` for doctrine with a DOI (e-mail in `VP_CONTACT`).
- **finance**: `search-econbiz` (ZBW EconBiz; `read econbiz:<record id>`), `search-openalex`, `search-crossref`, `search-europepmc`, `search-arxiv` (econ.*, q-fin.*); same chaining. Data series: `search-dbnomics` (DBnomics, keyless: ECB, Eurostat, IMF, OECD, INSEE, BIS, World Bank...; `read dbnomics:<provider>/<dataset>/<series>`: observations whose period ends before T, CURRENT values marked `as_of: "now (revised values; first releases not available)"`); `search-fred` / `read fred:<series id>` need `FRED_API_KEY` (else `skipped`, 0 request). v0.5.7: `search-edgar` / `read edgar:<CIK>/<accession>` (SEC filings, e-mail in `VP_CONTACT`), `search-opencitations`, `search-unpaywall`; ECB, Eurostat, World Bank indicators, IMF, OECD, BIS and INSEE series are reached via dbnomics.

Five-minute trial: `python3 -I tools/gateway.py --plugin plugins/cs-ai.md --T 2026-10-26 --run trial --state <state-dir> sources` then `... search-crossref "retrieval augmented generation" --n 5` (README "First run").

## Local dependencies

- **Python >= 3.9** (`code_capsule.py` uses `tomllib` on 3.11+, else `tomli` if installed, else a built-in minimal TOML parser; tested on 3.9 and 3.12); Linux/macOS (`fcntl`). **No pip dependency** at runtime (standard library only, README rule); the tests are `unittest` (`tests/test_code_capsule.py` also runs under `pytest`, which is optional).
- **git** (>= 2.x, tested 2.43) for `tools/code_capsule.py` (`git -C ... ls-tree / show / grep` at a SHA, read-only).
- **Claude Code CLI** (`claude -p`) or **Codex CLI** (`codex exec`) for `tools/verifier.py` and for the whole reading (`tools/whole_reading.py`): paid model calls, billed according to the host's current rules; not needed to search.

## What the report says about keys

- `gateway.py ... sources` returns `keys_present`: the **names** of the variables found by `key()` (plus `GITHUB` if `read_token()` finds a token), never the values, and `key_invalid`: the names of the keys a provider rejected during the run (also on every call answer and in `state/journal.jsonl`).
- `search-code` returns `github: {"status":"skipped","reason":"credential_missing"}` without token; the receipts in `state/requests.jsonl` carry host, status and SHA-256 of the bytes, never the URL nor the token. Engines that are not wired are listed under `not_wired` and refused cleanly.
- `state/journal.jsonl` -> `run.json` (`validate_card.py --header`) counts calls, errors and identifiers seen per command; it contains no key.
- `REPORT.md` carries the **"Source coverage"** block in its Methodology Appendix (active / degraded / skipped, with reason and link to obtain the key), checked by `validate_card.py`; the plugins additionally require a receipt of the sources (`credential: absent`, `not_configured`, `rate_limited`, quotas reached) at the end of the report. The first message of a run announces the sources skipped for lack of a key on the first run or when the set changes (SKILL.md section 0, `--announce`); the final message and the Source coverage block carry, where relevant, the suggestion of a free source that would have served this question (SKILL.md section 2, `--suggest`, `useful_when:` lines of the plugins).

## Identification contact (`VP_CONTACT`)

Level 2 sources and some APIs (SEC) ask for a contact in the User-Agent header. Set `VP_CONTACT` (environment variable, or the file `~/.config/vp/vp_contact.key`, same rule as the keys) to an address you are willing to share with the providers; a team or project address is best. The simplest way: `python3 -I tools/setup_keys.py contact` (hidden input, form checked: one `@` and a domain, file written 0600, then one Unpaywall request as a live check); `check_keys.py` lists `VP_CONTACT` with the keys of the biology, cs-ai, finance and law plugins and `--announce` reports its absence once. A value without `@` is shown as `invalid`. Without it, the skill identifies itself as "VanishingPoint/1 (research skill)" and skips the sources that require a contact, with a receipt.

Since v0.5.7 two wired engines need an **e-mail address** in `VP_CONTACT` (a value without `@` counts as absent for them): `unpaywall` (the API refuses calls without `email=`) and `edgar` (the SEC answers 403 to tools whose User-Agent declares no company contact). Without it they return `{"status": "skipped", "reason": "not_configured"}` with 0 request; the other engines are unaffected. `VP_CONTACT` is not a key: it is sent as the User-Agent contact to every host and as `email=` to `api.unpaywall.org` only. DataCite also grants a higher rate (1,000 instead of 500 requests / 5 min) when the User-Agent carries an e-mail.

## Follow-up, resume and the command-line tools (v0.6.0)

No new key. A follow-up (`tools/followup.py`) uses the same gateway, keys and `VP_CONTACT` as any run, with the parent's gateway cache
linked: an answer already fetched is not requested again. `tools/resume.py` reads the run's files only (no network, no key) and the
resumed run keeps the same gateway counter. The command-line tools not used by the skill by default (`summary.py`, `progress.py`,
`parse_date.py`, `new_run.py`, `cost.py`, `report_lang.py`) need no key and no network.

## Mechanism survey

The optional `mechanisms/` mode uses the existing gateway and plugin keys, with
`code_sources.key()` / `read_token()` and the active `VP_KEY_BROKER`. It has no
separate key variables or options. GitHub content search without
`VP_GITHUB_TOKEN` is skipped; keyless search and fixed-commit repository reads
remain available within anonymous service quotas and normal access/date checks. Never pass keys, secret environment variables or the private
folder to a mission. Direct public-page retrieval uses `mechanisms/tools/source.py`
without credentials; it reuses `sources._common.user_agent()` for `VP_CONTACT` and shares
one access/cache workspace across missions and Gap Chase rounds.
