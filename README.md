# Freegame Claims

A Python CLI scaffold for collecting Epic Games Store weekly giveaways and
Steam limited-time free-to-keep promotions on your own account.

`check-config` validates store selection. `scan` performs live read-only
discovery of Epic Games Store free-to-keep offers (Steam discovery is still a
stub), and `claim` remains a stub: claiming always happens manually in the
official store's browser session. The CLI never stores account passwords.

## Install

From the project directory with Python 3.11 or later:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install .
```

On Windows PowerShell, activate the environment with
`.\.venv\Scripts\Activate.ps1`.

## Usage

```sh
freegame-claims --help
freegame-claims --config config.example.toml check-config
freegame-claims --config config.example.toml scan
freegame-claims --config config.example.toml claim
```

`scan` also accepts `--from-file PATH` to parse a saved Epic promotions JSON
payload offline instead of calling the network.

You can also run `python -m freegame_claims --help`.

Copy `config.example.toml` to `config.toml` to customize the store flags.
Place `--config PATH` before the command. Both stores are enabled by default,
and at least one must remain enabled. The config accepts only the boolean
`epic` and `steam` flags under `[stores]`.

| Exit code | Meaning |
| --- | --- |
| `0` | Help displayed or configuration validated. |
| `2` | Invalid command-line arguments or configuration. |
| `3` | The requested store operation is a stub. |

See [ARCHITECTURE.md](ARCHITECTURE.md) for the browser sign-in flow,
platform requirements, and phased roadmap. Licensed under the
[MIT License](LICENSE).
