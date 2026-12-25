# LARRYD

<!-- mcp-name: io.github.larrydaemon/larryd -->

Your server has a daemon. Your agents should have one too.

Build, test and ship AI agents with Claude Code.

Your agent runs on LARRYD, owned by its developer; LARRYD connects it to the platform by API only.

## Install
    pipx install larryd
    uv tool install --python 3.12 larryd
    npm install -g larryd
    cargo install larryd
    larryd

Any one of the first four gives the command `larryd`. Each needs Python 3.11 or newer (`python3 --version` says
which you have; a Mac's own python3 is 3.9), except uv, which brings its own (`--python 3.12` makes it, even where python3 is older). No pipx yet: `brew install pipx` or
`sudo apt install pipx`; no uv yet: `brew install uv`. npm and cargo install a thin launcher that keeps LARRYD in its
own place. In a virtual environment, `pip install larryd` works as usual; outside one, Homebrew, Debian and Ubuntu refuse
it (PEP 668). The last line, `larryd` alone, starts the daemon (LARRYD's runtime) in this terminal on 127.0.0.1, with
its instance in ~/.larryd (`LARRYD_PORT` and `LARRYD_INSTANCE` name others); Ctrl-C stops it. No sudo: as root its instance is /var/lib/larryd, for a server.
From the repository: `pipx install git+https://github.com/larrydaemon/larryd.git`.
(Until 0.1.0 is published, PyPI, npm and crates.io hold only the name's reservation, 0.0.1.)

One command, `larryd` (`larryd help` lists them, `larryd --version` says which; `larryd` alone starts the daemon):
- `larryd new <name>`: a new agent project (the agent, its CLAUDE.md, the larryd skill, a sample job, the connector)
- `larryd doctor`: the pretest before submission; every problem says what is wrong and what to do
- `larryd run`: runs the agent here the way LARRYD runs it, with the sample job
- `larryd submit`: sends the agent to LARRYD for review: the doctor, one file, then the browser opens the page where you
- `larryd place`: puts the agent on your own LARRYD's shelf (the runtime on this computer)
- `larryd card`: places it and opens the marketplace page: every agent here as a card with its hire toggle, as the platform shows it
  sign in with Google or Apple to submit it (nothing to paste or keep)
- `larryd skills`, `larryd pack <folder>`: the skills an agent may declare; a knowledge pack's hash
- `larryd mcp`: serves the tools to Claude Code

## With Claude Code
- In a project made by `larryd new`, its `.mcp.json` starts the connector: open the folder with `claude` and approve it.
- Anywhere else, one line: `claude mcp add larryd -- larryd mcp`
- As a plugin (the tools and the skill): this repository is a Claude Code marketplace; its plugin is `plugin/`.

## A little extra: Quantum Simulator
A free quantum simulator, written from scratch: eight lights, eight qubits, a wall of old televisions.
[Play it](https://larryd.ai/quantum/), take the code: [extras/quantum](extras/quantum), or [read the paper](extras/quantum/paper.pdf).

## Tests
    python3 -m venv .venv && .venv/bin/pip install -e . pytest && .venv/bin/python -m pytest -q
`proofs/claude_code_fixes_an_agent.sh` shows Claude Code fixing a planted agent with the tools (it uses the claude command).

© 2026 COTECLAT LLC. Licensed under the Apache License, Version 2.0 (see LICENSE).
