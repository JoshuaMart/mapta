# MAPTA clean

An AI agent that pentests a web target and writes a report of what it could
prove. Same agents, tools and behaviour as [`mapta-base-fixed`](../mapta-base-fixed),
rewritten as a layered Python 3.14 application with no global state and a test
suite that needs neither network nor Docker.

## How it works

```
main agent ──► sandbox_agent    ──┐
           └─► validator_agent  ──┴──► commands and Python in a Docker sandbox
```

- **main agent** plans the test and writes the report. It never touches the
  sandbox itself: it delegates.
- **sandbox_agent** explores and exploits the target.
- **validator_agent** reproduces each finding independently before it is reported.

Each scan has a round budget (`MAX_ROUNDS`, 100 by default) shared by all three
agents. An agent that runs out writes its report from what it already has.

## Install

Requires Python 3.14+, Docker, and an API key for the model provider.

```bash
python3.14 -m venv .venv && source .venv/bin/activate
pip install -e ".[dotenv]"        # add ,dev for the tests and linters
cp .env.example .env              # then set LLM_PROVIDER and LLM_API_KEY
```

## Run

```bash
mapta -t https://target.example.com      # one target
mapta -f targets.txt -c 4                # a file of targets, four at a time
mapta -t https://a.test -m deepseek-v4-pro
mapta --list-tools                       # tool schemas, no API key needed
```

Each target gets a report, `scan-results/<target>.md`, and a JSON usage log
beside it. `-v` logs every tool output. Exit code: `0` every scan completed,
`1` at least one failed, `2` bad configuration. `mapta --help` lists every
flag.

## Configuration

Everything is set in `.env`. [`.env.example`](.env.example) documents each
variable: model, sandbox, scan, Telegram alerts.

| `LLM_PROVIDER` | Endpoint | Default model |
|---|---|---|
| `openrouter` (default) | `https://openrouter.ai/api/v1` | `openai/gpt-5` |
| `deepseek` | `https://api.deepseek.com` | `deepseek-flash` |
| `openai-compatible` | `LLM_BASE_URL`, required | `LLM_MODEL`, required |

## Code layout

Dependencies point inwards: a layer imports only the ones below it.

| Layer | Package | Contents |
|---|---|---|
| Interface | `mapta.interface` | The CLI, and `container.py`, where adapters are chosen |
| Infrastructure | `mapta.infrastructure` | Model client, Docker sandbox, Telegram, mail.tm, report files |
| Application | `mapta.application` | Scan service, agent loop, tools, prompts |
| Domain | `mapta.domain` | Data types, errors, and the ports the rest depends on |

```bash
pytest && ruff check src tests && mypy
```

## Benchmark

Scores on the XBOW validation benchmarks and how to run them:
[`bench/`](../bench/README.md).
