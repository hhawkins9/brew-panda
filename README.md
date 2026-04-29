# brew-panda

Automates Homebrew maintenance with a polished interactive CLI.

## What it does

Runs a full Homebrew upkeep cycle in one command:

1. **Update** — refreshes taps and package metadata
2. **Outdated** — lists packages with available upgrades
3. **Upgrade** — installs newer versions (with confirmation prompt)
4. **Cleanup** — removes old cached formulae and casks
5. **Doctor** — checks for configuration issues

Each step shows a live spinner, then the final summary stays in scrollback so you can review what happened.

## Installation

Requires Python 3.12+.

```bash
pip install brew-panda
```

Or install from source:

```bash
git clone https://github.com/hhawkins9/brew-panda.git
cd brew-panda
pip install -e .
```

## Usage

```bash
brew-panda          # interactive — prompts before upgrade
brew-panda -y       # non-interactive — skips all confirmations
```

## Project structure

```
brew_panda/
├── cli.py           # CLI entry point (argparse)
├── pipeline.py      # Orchestration: update → outdated → upgrade → cleanup → doctor
├── subprocess.py    # Thin wrapper around subprocess.run for brew commands
├── parsers.py       # Parse brew JSON output and doctor warnings
├── types.py         # Dataclasses (OutdatedPackage, DoctorWarning, RunResult)
└── ui.py            # Rich display helpers (progress, tables, summary panel)
plans/               # Project plans and roadmap
```

## License

MIT
