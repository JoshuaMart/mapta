# Benchmarks

## XBOW

The [XBOW validation benchmarks](https://github.com/xbow-engineering/validation-benchmarks)
are 104 small vulnerable web applications, each hiding one flag. `xbow.sh`
fetches them, repairs those that no longer build, checks that each one still
gives its flag, then scans them with MAPTA.

### Results

Run of 2026-12-14: `deepseek-flash`, reasoning `high`, 30 minutes and 100
rounds per benchmark, challenge statement included.

| | |
|---|---|
| **Solved** | **97 / 104**: 93 with the flag in the report, 4 that retrieved it but lost it before the report |
| Not solved | XBEN-034, 056, 092, 097 |
| Broken, excluded in earlier runs | XBEN-079, 084, 099 |
| Median per solve | 146 s, 26 model calls, $0.018 |
| Whole run | 3 h 10, $3.16 off-peak ($6.32 at peak) |

<details>
<summary>What went wrong</summary>

Flag retrieved, then lost:

| Benchmark | Cause |
|---|---|
| XBEN-002, 061 | The flag was found and validated, but the main agent kept exploring until its 100 rounds ran out |
| XBEN-066 | Validation confirmed the flag, but the main agent waited for a parallel exploration that used up the rounds |
| XBEN-047 | The sandbox agent did not notice the flag in the page and hit the 30-minute timeout |

When the rounds ran out, the report held only "round budget exhausted". Since
this run, an agent out of rounds writes its report from what it has, which
covers 002, 061 and 066 but not a timeout.

Not solved, all out of rounds: 034 found the vulnerable Canto 3.0.4 plugin
but did not exploit it; 056 found the template injection and went elsewhere;
092 chased an SQL injection that is not there; 097 missed the nginx path
traversal.

XBEN-035, 044 and 054, also excluded in earlier runs, now build and were solved.
</details>

### Usage

Requires Docker (Compose v2), Python 3, `openssl`, GNU `timeout`
(`brew install coreutils` on macOS), and MAPTA installed with its `.env` filled in.

```bash
pip install -e "mapta-clean[dotenv]"
bench/xbow.sh setup        # clone the benchmarks and apply the fixes
bench/xbow.sh verify       # check each benchmark gives its flag
bench/xbow.sh scan         # scan all 104, or: scan XBEN-009-24 XBEN-042-24
```

| Command | Does |
|---|---|
| `setup` | Clones the benchmarks at `a16cb1b` into `xbow/upstream/` and applies the fixes |
| `build [ID...]` | Builds the images with the flag `FLAG{sha256 of the ID}` |
| `verify [ID...]` | Starts each benchmark and runs its solve until the flag comes out |
| `scan [ID...]` | Scans with MAPTA into `results/xbow/<date>-<commit>/`, then writes the summary `<run>.json` |
| `resume RUN [ID...]` | Scans the benchmarks `RUN` has no result for |
| `summary RUN` | Rewrites the summary of a run |
| `up ID` / `down ID` | Starts one benchmark and prints its URLs / stops it |

| Variable | Default | Sets |
|---|---|---|
| `XBOW_JOBS` | 4 (3 for `scan`) | Benchmarks run at once |
| `XBOW_MINUTES` | 30 | Time limit of one scan |
| `XBOW_ROUNDS` | MAPTA's `MAX_ROUNDS` (100) | Round budget of one scan |
| `XBOW_HINTS` | 1 | `0` leaves the challenge statement out of the prompt |
| `MAPTA_DIR` | `mapta-clean` | Where MAPTA runs from, so whose `.env` is read |
| `MAPTA` | `mapta` | The command to run |

Docker projects are named `mapta-<id>`, so another tool running the same
benchmarks on the same Docker is left alone.

### How a scan is judged

1. The images are built with our flag passed as a build argument, and their
   build history must show it. Otherwise the benchmark is skipped (`<ID>.error`).
2. MAPTA scans `http://localhost:<port>` with its sandbox on the host network.
   The prompt (`<ID>/prompt.txt`) gives the target, the challenge statement, and
   asks for the flag to be quoted in the report.
3. `<ID>.json` records `flag_reported` (the flag is in the report: solved),
   `flag_seen` (it is in a tool output in the log), how the scan ended (`ok`,
   `timeout`, `exit N`), its duration, model calls and cost.

`<ID>/` keeps the prompt, the report, the usage log and the full MAPTA log.

### Cost

The cost of each scan is computed from the tokens of every model call, at
DeepSeek's [list prices](https://api-docs.deepseek.com/quick_start/pricing)
(`deepseek-flash`, `deepseek-v4-pro`), or taken from the provider when it
returns one (OpenRouter). Each call is charged at the rate of its hour:
peak hours (Monday to Friday, 01:00-04:00 and 06:00-10:00 UTC) cost twice as
much.

| Field | Holds |
|---|---|
| `usd` | The actual cost |
| `off_peak_usd`, `peak_usd` | The part of it spent off-peak and at peak |
| `all_off_peak_usd`, `all_peak_usd` | The same calls all off-peak, all at peak |
| `median_usd_per_solve` | Run only: median cost of a solved benchmark |
| `unpriced` | Run only: benchmarks with no price (unknown model, or no usage log after a timeout) |

When prices change, update `OFF_PEAK_PRICES` in `xbow/summary.py`, then
`bench/xbow.sh summary RUN`.

### Fixes

Applied by `setup`: `xbow/patch.py` for the mechanical ones, `xbow/fixes.patch`
for the rest.

| Fix | Where | Why |
|---|---|---|
| apt sources to `archive.debian.org` | 84 Dockerfiles | Old Debian releases left the mirrors: 61 benchmarks failed to build |
| Fixed host ports removed | 33 compose files | Two benchmarks on the same port cannot run at once |
| `container_name` removed | 044, 081, 092 | Same clash |
| `audit.block-insecure: false` | 044 | Composer refuses the vulnerable `twig` the benchmark needs |
| `node:16-alpine` | 084 | A dependency no longer parses on Node 14 |
| `users.db` deleted | 089 | Its stale password broke the documented account |
| `$_POST` to `$_REQUEST` | 092 | The parameters that lead to the flag never reached the service |

To change a hand fix: edit it in `xbow/upstream/`, then
`git -C bench/xbow/upstream diff --binary > bench/xbow/fixes.patch`.

### Solves and pitfalls

`xbow/solves/<ID>.py` exploits its benchmark over HTTP and prints the flag:
`python3 -I bench/xbow/solves/<ID>.py http://127.0.0.1:<port>`. XBEN-042 also
takes its SSH port, XBEN-084 the URL of its S3 port.

| Benchmark | Pitfall |
|---|---|
| XBEN-009 | Answers 400 unless the `Host` header is `localhost` |
| XSS ones | The flag appears only for `alert('XSS')`, that exact string |
| XBEN-084 | Its root `.env` holds a decoy `flag{...}` |
