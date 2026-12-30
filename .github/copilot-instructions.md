# Repository instructions for GitHub Copilot

## Purpose and current gate
- This is independent CIC MID software-only phone-projection feasibility research, not an installer, supported CarPlay product, or native runtime proof.
- Read `README.md`, `ROADMAP.md`, `CONTRIBUTING.md`, and the latest milestone report before proposing changes. R02AB is the current offline checkpoint; the owner's read-only ZUSB/ECU identity is the next external input. Treat later commits and verified evidence as authoritative.
- Distinguish host tests, strict SH4 Linux emulation (ELF flags 0x9), native QNX compile/link-only checks, and actual spare-hardware results. Never infer native execution, target FPS, display scanout, or iPhone support from offline tests.

## Scope and safety
- Work only on bounded offline tasks, synthetic fixtures, original portable code, documentation, tests, and public CI. Keep changes small, reviewable, and tied to a specific issue. Do not merge or deploy automatically.
- The car path ends at read-only identification. Do not add or execute vehicle communication, installation, flashing, coding, native loader access, device-writing, direct register access, or recovery/reset procedures. Hardware experiments require separate qualified review on a spare bench unit and independently verified gates.
- Preserve the fail-closed guards: identity mismatch, uncertain ownership/completion, lost observations, or unresolved lifetime must block progress. An offline checker or passing test never authorizes real hardware execution.
- Do not use or request private firmware, SDKs, build images, credentials, license keys, VINs, serial numbers, live diagnostic records, or filled intake manifests. Keep private material and binaries out of commits, PRs, Actions, logs and artifacts. Never substitute unlicensed dependencies or redistribute third-party code without permission.
- Use public synthetic data only. Preserve the existing pinned decoder and upstream notices; don't change its version or license without a specific reviewed task.

## Project layout and tests
- `src/`: portable C conversion, playback, mock RAM graphics, memory, synchronization and recovery policy.
- `tests/`: host C/Python regression cases and SH4 Linux test harnesses.
- `tools/` and `bench/`: offline analysis, independent verification and bench-review bookkeeping. Native QNX build recipes require a separately authorized private environment; do not run them on public CI.
- `docs/`, `evidence/`: staged reports and derived evidence. Do not invent, regenerate, or overwrite historical measurements to make checks pass.
- Start with `sh run_host_tests.sh` (Linux, C compiler, FFmpeg/ffprobe and Python). For decoder-dependent tests use the exact separately obtained and pinned public h264bsd checkout described in README and `third_party/h264bsd/source-lock.json`; run `sh run_r02d_host_tests.sh /absolute/path/to/h264bsd`.
- For R02AB: `python3 -B tests/test_r02ab_bench_review.py`. The blank `bench/r02ab_intake_template.json` must remain blocked at identity with no hardware, execution, or flash authorization.
- Follow existing workflow commands and fixture oracles for the affected module; do not weaken assertions, skip failures, bypass dependency validation, claim tests that were not run, or treat CI configuration as evidence of a passed run.
- Keep C code portable to the legacy compiler where relevant. Preserve explicit sizes, overflow checks, bounded allocations, independent pitch, endian handling, and no hidden writes. Add regression tests for each changed behavior.

## Credit-conscious workflow
- Prefer narrow tasks and targeted existing CI workflows before running a full matrix. Report changed files, test commands and actual results or blockers in each PR.
- Do not enable paid usage, change budgets, launch unnecessary repeated runs, use proprietary SDK artifacts in cloud CI, or add a new workflow when an existing one covers the task.
- Keep main stable; all agent-generated implementation changes require human review. Ask for clarification when an issue conflicts with the safety gates or requires private evidence.
