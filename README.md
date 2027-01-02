<!-- =============================================================================
URTC-GATEWAY
Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
GPL-3.0-or-later - see LICENSE
============================================================================= -->

<p align="center">
  <img src="images/URTC_GATEWAY_BANNER.svg" alt="URTC-GATEWAY banner" width="100%">
</p>

# 🛡️ URTC-GATEWAY

<p align="center">🇺🇸 <b>English</b> | <a href="README_spa.md">🇪🇸 Español</a> | <a href="README_fra.md">🇫🇷 Français</a> | <a href="README_ita.md">🇮🇹 Italiano</a> | <a href="README_deu.md">🇩🇪 Deutsch</a> | <a href="README_zho.md">🇨🇳 简体中文</a> | <a href="README_jpn.md">🇯🇵 日本語</a> | <a href="README_por.md">🇵🇹 Português</a></p>

### A gateway in front of the CAN bus: the identifiers a host may send, a rate limit and a session key

<p align="center">
  <img src="https://img.shields.io/badge/License-GPL%203.0--or--later-blue.svg" alt="GPL 3.0 or later">
  <img src="https://img.shields.io/badge/Format-Python-083fa1.svg" alt="Format">
  <img src="https://img.shields.io/badge/Languages-8-00E5FF.svg" alt="Languages">
  <img src="https://img.shields.io/badge/Version-0.1.7-0f6cbd.svg" alt="Version">
  <img src="https://img.shields.io/badge/Tests-569-2ea44f.svg" alt="Tests">
  <img src="https://img.shields.io/badge/Maturity-scaffolding-FFB020.svg" alt="Maturity">
</p>

---

**Honesty check - what actually runs today:** this repository holds a gateway written as software: the list of identifiers is made from the protocol specification, the payload of every frame is checked against it, the rate is limited, and a peer has to prove it holds a key. All of it is tested in CI with fakes and a local socket. It has been tried on a bench with a real board over USB-CAN; no installation uses it yet, and what changed since then is tested only with fakes.

---

> **Safety and security status:** this ecosystem is not a certified safety system, and no populated URTC board exists yet. The main bootloader checks firmware images with CRC32 and an Ed25519 record against a table of public keys and holds no secret; official releases are signed with the release image-signing key, while bench builds trust a public development key (`signing_key_kind: dev`), so anyone can produce an image a bench bootloader accepts; nothing has been transmitted to a real board. Read the [security baseline](https://github.com/JuanenRac/URTC-DOCS/blob/main/docs/SECURITY_BASELINE.md) and the [threat model](https://github.com/JuanenRac/URTC-DOCS/blob/main/docs/THREAT_MODEL.md) before relying on any statement here for the safety of a person.

## 📋 At a glance

| | |
|---|---|
| Version | `0.1.7` |
| Maturity | Scaffolding |
| Tests | 569 |
| Stack | Python / CAN / HMAC |
| Target | The PC of the person using it |
| On real hardware | Tried on a bench with a real board over USB-CAN; the changes made since then are tested only with fakes or a simulator |

**Jump to:** [Overview](#-overview) · [Architecture](#-architecture) · [Security](#-security--safety) · [Interfaces](#-interfaces) · [Configuration](#-configuration) · [Quick start](#-quick-start) · [Testing](#-testing) · [Structure](#-repository-structure) · [Related](#-related-projects)

<!-- urtc-section:status_gateway -->
## 🚦 Project status

🟢 done and verified · 🟡 works, with known limits · 🟠 half done or not verified · 🔴 not done or not working. Nothing is green if it never ran on real hardware.

| Part | Status | What the repository can show |
| --- | :---: | --- |
| Software | 🟡 | Works on a PC and against the simulator; tried on a bench with a real board. |
| Tests | 🟡 | The test suite passes in the CI on every push. |
| Real hardware | 🟡 | Tried on a bench with a real board; not in daily use, and the latest changes have not been repeated on it. |
| Security | 🟡 | Lets only listed identifiers through and limits their rate; checked on a PC; the latest rules never on a real bus. |
| Interface and protocols | 🟡 | The routes or messages it offers are documented and tested with a client; not every client has used them yet |
| Documentation | 🟡 | README in eight languages and reference documents; the translations were not reviewed by native speakers. |

<!-- /urtc-section:status_gateway -->

## 🎯 Overview

The CAN bus of the tool head has no sender authentication: any node on the wires is obeyed. When an installation cannot keep the bus closed, this gateway sits in front of it:

* **Identifier list, made from the specification:** only the identifiers a host sends cross towards the bus; the dangerous ones (bootloader, update of the expansion slave, erase of the saved state, every persistent setting) are refused unless the operator unlocks them. [The table of identifiers](docs/ALLOWED_IDS.md) is generated.
* **Payload check:** a frame must have the length and the values the specification allows (a setpoint inside its range, a direction that exists, the magic bytes where they are required).
* **Rate limit:** a token bucket per identifier and for the whole link, and a harder one for an unlocked dangerous identifier.
* **Session key:** a peer proves it holds a key with an HMAC over a nonce of the connection, a counter and the frame, so nothing recorded can be replayed.
* **Every protection can be switched off:** from the configuration file or the command line, and the program lists each protection that is off when it starts. It does not encrypt, and it does not replace the hardware measures of the threat model.

## 🧩 Role in URTC

The threat model of the URTC repository says that, if an installation cannot keep the bus closed or cannot avoid bridging it to a network, the protection belongs in a gateway in front of the bus and not in each tool head. This repository is that gateway: useful for a tunnel between the robot controller and the tool heads and for exposing the bus to a network. It uses the protocol specification of URTC-COMMON as its only source of identifiers and layouts.

## 🏛️ Architecture

<p align="center">
  <img src="images/architecture.svg" alt="URTC-GATEWAY architecture: who uses it, what it holds and what it depends on" width="100%">
</p>

How the parts of this repository fit together: who uses it, what it holds and what it depends on. The picture is drawn from `docs/architecture.json` and checked against the code.

<!-- urtc-section:screenshots -->
## 🖼️ Screenshots

Captured on a test bench with made-up sample data and no real installation behind them.

<p align="center">
  <img src="images/screenshots/identifier-policy.png" alt="Policy of every identifier" width="100%">
</p>

<p align="center"><em>What the gateway does with every CAN identifier: forward it or refuse it, in each direction.</em></p>

<p align="center">
  <img src="images/screenshots/options.png" alt="Effective options" width="100%">
</p>

<p align="center"><em>The effective options: every protection is on by default.</em></p>
<!-- /urtc-section:screenshots -->

## 🔒 Security & Safety

| Threat | Defence |
|---|---|
| A node on the wires sends a dangerous command (bootloader, update of the expansion slave, erase of the saved state, a persistent setting) | The identifier list refuses them until the operator unlocks them with `--unlock-dangerous` |
| A value outside what the protocol allows (a setpoint out of range, a direction that does not exist, wrong magic bytes) | The payload check refuses the frame |
| A runaway or hostile sender floods the bus | A token bucket per identifier and for the whole link, and a harder one for an unlocked dangerous identifier |
| A recorded message is sent again | The session key: an HMAC over a nonce of the connection, a counter that must grow and the frame, so a recording is useless later and elsewhere |
| The gateway is reachable from a network without a key | Listening on a non-local address without a session key is refused unless `--allow-open-network` is given |

It does not encrypt: the bus is not a secret. It does not stop a peer that holds the key and misbehaves; the list, the payload check and the rate limit are there for that, and the watchdogs of the tool heads. It does not replace the hardware measures of the CAN threat model (an interlock that no frame can close, a closed bus, a stop that cuts power). It has never been used on a real bus.

## 🔌 Interfaces

The command line is `urtc-gateway` (or `python -m urtc_gateway.cli`):

| Command | What it does |
|---|---|
| `policy` | shows the effective options and a warning for each protection that is off |
| `ids` | lists every identifier and what the gateway does with it |
| `keygen FILE PEER [PEER ...]` | writes a key file with a new random key for each peer (owner-only, never over an existing file, keys are not shown); give each peer only its own line |
| `run` | listens on a TCP port (`--host`, default `127.0.0.1`; `--port`, default `8765`) and forwards to a bus (`--bus loopback`, a pyserial URL such as `socket://127.0.0.1:7777`, or the serial port of an SLCAN adapter; `--bitrate`, default 1000000; `--serial-baud`, the speed of the serial port of the adapter, default 115200) |

**The line protocol.** On connection the gateway sends `{"type": "hello", "nonce": "<hex>", "session": true}`. Every message the peer sends is one JSON object per line: `{"id": 304, "data": "012C", "peer": "controller", "counter": 1, "mac": "<32 hex digits>"}`. `mac` is the first 16 bytes of HMAC-SHA256, with the key of the peer, over `urtc-gw/1|<nonce>|<counter>|<id as three hex digits>|<data as hex>`; the counter has to grow with every message of the connection and the nonce is new for every connection. A refused message is answered with `{"type": "refused", "code": "<reason>"}`, and the frames of the bus come back as `{"type": "frame", "id": ..., "data": "<hex>"}`. See [the policy](docs/POLICY.md).

## ⚙️ Configuration

Every protection is on by default and every one can be switched off, in a JSON configuration file (`--config FILE`, `"schema": 1`; an unknown section or option, a wrong type or a negative rate is an error that says what is wrong) and on the command line, which overrides the file. A protection that is off, or loosened, is listed as a warning when the program starts.

| Protection | File section | Off / on | What it does |
|---|---|---|---|
| Identifier list | `whitelist.enabled` | `--no-whitelist` / `--whitelist` | only the identifiers a host sends cross towards the bus |
| Dangerous identifiers | `whitelist.unlock_dangerous` | `--unlock-dangerous` | the bootloader, the expansion-slave update, the erase of the saved state and every persistent setting stay refused until unlocked |
| Actuator commands | `whitelist.allow_actuators`, `.actuator_peers` | `--actuators` / `--no-actuators`, `--actuator-peer` | commands that move, heat or switch an output cross from every peer (on by default); switched off, only from the peers of the key file that are named, the rest are refused as `actuator` |
| Image header of an update | `update_image.header` | `--image-header` | an update whose image has no header inside it is forwarded with a note in the audit (`warn`, the default), forwarded as it is (`accept`) or refused (`require`); a header that is there is always checked, and the rest of an update with a bad header is refused |
| Refused updates after a restart | `update_image.remember_refused`, `.state_file` | `--no-remember-refused` / `--remember-refused`, `--update-state-file` | a refused update is written to a state file (one per bus in the `.urtc-gateway` folder of the home folder) and stays refused after a restart of the gateway, until a new start frame (on by default); an update whose header had not been read at the restart is refused too; a file that is there but cannot be read refuses every update until a new start frame |
| Bus that mixes speeds | `bus_health.tec_warn`, `.rec_warn`, `.bus_off_warn`, `.legacy_heads` | - | the gateway keeps the health frames (`0x1B8`) it reads from the bus and the `summary` lists `bus_warnings`: error counters (96 by default) or bus-offs (1) of the heads that are heard, and a head named in `legacy_heads` (built for 500 kbit/s); a head at another speed cannot be heard, so the bus is recognised by its symptoms |
| Added / removed identifiers | `whitelist.extra_allow`, `whitelist.deny` | `--allow-id`, `--deny-id` | add an identifier by hand, or take one out whatever the rest says |
| Payload check | `payload.enabled` | `--no-payload-check` / `--payload-check` | length and values must be those the specification allows |
| Rate limit | `rate.*` | `--no-rate-limit` / `--rate-limit` | 20 frames per second and a burst of 10 per identifier, a burst of 50 for the link, a burst of 2 for an unlocked dangerous identifier; `rate.overrides` gives an identifier its own rate and burst |
| Session key | `session.enabled`, `session.key_file` | `--no-session` / `--session`, `--key-file` | a peer proves it holds a key |
| Outbound filter | `outbound.enabled`, `outbound.rate_hz` | `--no-outbound-filter` / `--outbound-filter` | only what a board sends goes towards the network, at up to 500 frames per second |
| Open network | `server.allow_open_network` | `--allow-open-network` | listening on a non-local address without a session key is refused unless asked for |
| Send timeout | `server.send_timeout_s` | - | a message towards the peer that cannot be written for this long (30 seconds by default, 0 for no limit) ends the connection |
| Authentication deadline | `server.auth_timeout_s` | - | with sessions, a peer that has not sent one valid message within this time (30 seconds by default, 0 for no limit) is disconnected |
| Deadline while somebody waits | `server.auth_timeout_waiting_s` | - | with sessions, while another connection waits for the place, a peer that has not proved its key is disconnected after 3 seconds (0 for no shorter limit) |
| Warnings during a connection | `bus_health.report_every_s`, `.report_to_peer` | - | the warnings of the bus are written to the log when they change, looked at every 10 seconds (0 only at the end); sent to the peer too only if asked (off by default) |
| Idle deadline | `server.idle_timeout_s` | - | a peer that has sent nothing for this long is disconnected (0 for no limit, the default) |
| Idle deadline while somebody waits | `server.idle_timeout_waiting_s` | - | a peer that has sent nothing for this long gives the place up when another connection is waiting (15 seconds by default, 0 to use only the idle deadline); a peer that only listens sends `{"type":"ping"}` |
| Connection check | `server.keepalive_s` | - | after this many seconds of silence the system asks whether the peer is still there, so that a cut network ends the connection (10 by default, 0 for no check) |
| Switch off on losing the peer | `server.safe_off_on_peer_loss` | - | when a peer that sent an actuator command leaves, or the gateway is stopped, the dangerous outputs are told to switch off (on by default) |
| Keep the electromagnet | `server.keep_magnet_on_peer_loss` | - | that switch-off leaves the electromagnet as it is, so that the part it holds does not fall (on by default); `false` releases it too. The emergency stop releases it as before (tested against a simulated bus only) |
| Queue towards the peer | `server.send_queue` | - | frames of the bus wait in a queue of this size for a writer of their own, so a peer that reads slowly costs the oldest frames and not the bus reader (0 writes each frame at once, the default); every dropped frame is counted as `out_slow_peer`; only in the file |
| Bus before the key | `server.forward_bus_before_auth` | - | with sessions, frames of the bus are shown to a peer only after it proved its key; `true` shows them from the start (off by default) |

A peer can ask for the state (`{"type":"status"}`) and prove its key without sending a frame; [`examples/client.py`](examples/client.py) shows how, and [`docs/urtc-gateway.service`](docs/urtc-gateway.service) runs the gateway as a service.

```json
{
  "schema": 1,
  "session": {"enabled": true, "key_file": "keys.txt"},
  "rate": {"per_id_hz": 20, "per_id_burst": 10, "overrides": {"0x160": [5, 2]}},
  "whitelist": {"extra_allow": ["0x1B0"], "deny": []},
  "server": {"host": "127.0.0.1", "port": 8765}
}
```

## 🚀 Quick start

**Requirements:** Python 3.10 or newer; pyserial only to use a real SLCAN adapter

```bash
python tools/make_id_table.py --check                              # the table of identifiers is current
python -m pytest tests -q                                          # the tests
python -m urtc_gateway.cli policy                                  # the effective options and a warning for each protection that is off
python -m urtc_gateway.cli keygen keys.txt controller              # a new key file (owner-only, never overwritten)
python -m urtc_gateway.cli run --key-file keys.txt --bus loopback  # listen on 127.0.0.1:8765 with nothing on the bus
python -m urtc_gateway.cli run --key-file keys.txt --bus socket://127.0.0.1:7777  # the virtual board of URTC-COMMON (or any pyserial URL) in place of an adapter
```

<!-- urtc-section:compatibility -->
### Requirements & compatibility

Which versions of the URTC programs work together, and which protocol version each one speaks, is listed in the compatibility table that URTC-COMMON generates: [docs/COMPATIBILITY.md](https://github.com/JuanenRac/URTC/blob/main/docs/COMPATIBILITY.md). The notes of a release of the repositories that carry `tools/changelog_section.py` (the firmware, the flasher, the tester and the updater) are the section of the CHANGELOG of that version followed by this table: `python tools/changelog_section.py VERSION --compat`.
<!-- /urtc-section:compatibility -->

## 🧪 Testing

The suite has 569 tests (`python -m pytest tests -q`): the identifier list, the payload check, the rate limit, the session and its refusals, the options and the configuration file, the command line, a test over a real local socket and the serial end against a fake port. One test skips where its optional dependency is missing. `python -m mypy` type-checks the package and `ruff check .` the sources.

## 🏗️ Build & Release

`build.sh` / `build.bat` install the package and run the tests; `build-test.sh` / `build-test.bat` check without changing any version; `run.sh` / `run.bat` start the command line (`policy`, `ids`, `keygen`, `run`). `python tools/make_id_table.py` writes the table of identifiers of [docs/ALLOWED_IDS.md](docs/ALLOWED_IDS.md) from the specification (`--check` compares).

## 📂 Repository Structure

<p align="center">
  <img src="images/repository-structure.svg" alt="Repository structure of URTC-GATEWAY" width="100%">
</p>

<details>
<summary>Text version of the tree</summary>

```text
URTC-GATEWAY/
├── src/urtc_gateway/                                the gateway: identifier list, policy, rate limit, session keys, options, TCP and serial ends, command line
├── docs/                                            the options (POLICY.md) and the generated table of identifiers
├── examples/                                        a small client that proves a key and asks for the state
├── tests/                                           unit tests, one on a real socket
├── tools/                                           make_id_table.py and shared tools
├── images/                                          banner, icon, README pictures and screenshots
├── .github/                                         CI workflow, issue and pull-request templates
├── build.sh build.bat                               build scripts
├── build-test.sh build-test.bat                     build and test scripts that change nothing in the repository
├── test.sh test.bat                                 run the tests
├── run.sh run.bat                                   start the program
├── urtc.project.json                                manifest: version, role, maturity and build command
├── CHANGELOG.md                                     what changed in each version
├── SECURITY.md SUPPORT.md LICENSE                   security policy, support and license
├── CONTRIBUTING.md CODE_OF_CONDUCT.md               how to contribute and the code of conduct
├── .gitattributes .gitignore                        Git settings
├── bump_version.py bump_manifest_version.py         scripts that raise the version
└── pyproject.toml requirements-dev.lock ruff.toml   package, locked tools and lint settings
```

</details>

## 🗺️ Roadmap & Known limits

**Known limits today**

* It has been tried on a bench with a real board over USB-CAN; no installation uses it yet, and what changed since then is tested only with fakes.
* The heating, laser and welding heads still need the hardware measures of the threat model: an interlock that no frame can close, a closed bus and a stop that cuts power.
* It does not encrypt and does not stop a peer that holds the key and misbehaves.

**Next**

* Try it between a controller and a real tool head on a bench, behind the virtual board first.

## 🌍 Languages

README and texts exist in English, Spanish, French, Italian, German, Chinese, Japanese and European Portuguese.

## 🔗 Related Projects

URTC is made of independent repositories, each with its own version, tests and README. This is the family, by group:

* **URTC Tool Platform:**
  * [URTC](https://github.com/JuanenRac/URTC) - firmware of the tool-head board (25 tool profiles, CAN bootloader) and the CAN protocol reference.
  * [URTC-COMMON](https://github.com/JuanenRac/URTC-COMMON) - the CAN protocol written once as data (specification, generated tables, conformance vectors) and the code the programs share.
  * [URTC-FLASHER](https://github.com/JuanenRac/URTC-FLASHER) - desktop tool that updates the board firmware over CAN or over SWD/JTAG.
  * **URTC-GATEWAY** (this repository) - gateway in front of the CAN bus: lets only listed identifiers through, limits their rate and asks for a session key.
  * [URTC-SMART-RACK](https://github.com/JuanenRac/URTC-SMART-RACK) - hardware-independent C logic and command protocol for a tool rack with pre-heating and lifecycle tracking.
  * [URTC-TESTER](https://github.com/JuanenRac/URTC-TESTER) - desktop live CAN-bus tester that shows the controls and telemetry of the tool profile a board reports.
  * [URTC-VISION-TOOL](https://github.com/JuanenRac/URTC-VISION-TOOL) - sensor-frame protocol in C and a Python thermal/RGB companion for an inspection tool head.
  * [URTC-WEB-STUDIO](https://github.com/JuanenRac/URTC-WEB-STUDIO) - browser app that flashes and tests the board over Web Serial and SLCAN, with nothing to install.
* **Ecosystem Operations:**
  * [URTC-DEVTOOLS](https://github.com/JuanenRac/URTC-DEVTOOLS) - the shared repository tools of the family as one versioned set, with a lock file that tells a copy that was edited from one that fell behind.
  * [URTC-DOCS](https://github.com/JuanenRac/URTC-DOCS) - architecture, interfaces, security baseline and generated catalogue of the ecosystem, plus the tools that compare all repositories.
  * [URTC-UPDATER](https://github.com/JuanenRac/URTC-UPDATER) - desktop tool that detects, installs and updates the repositories of the URTC family, one explicit action at a time.

**Sister projects (independent, with the same base and tools):**

* **[HYDRA-UMC-DOCS](https://github.com/JuanenRac/HYDRA-UMC-DOCS)** - sister project: the documentation hub of HYDRA-UMC, an independent ecosystem that shares this one's base and tools
* **[ARMOR-DOCS](https://github.com/JuanenRac/ARMOR-DOCS)** - sister project: the documentation hub of A.R.M.O.R., the security ecosystem, also independent and on the same base
* **[JuanenRac](https://github.com/JuanenRac/JuanenRac)** - the profile and the status dashboard of all the ecosystems

## 📚 Documentation

Where to read more:

* [Policy: every option, its default and how to switch it](docs/POLICY.md)
* [Identifiers: what the gateway does with each one](docs/ALLOWED_IDS.md)
* [Changelog of this repository](CHANGELOG.md)
* [License (GPL-3.0-or-later)](LICENSE)
* Questions, ideas and reports: electrohobby3d@gmail.com

## 🤝 Contributing & Community

* Before a pull request run `URTC_CI=1 python tools/ci_validate.py`: it must pass. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [code of conduct](CODE_OF_CONDUCT.md).
* The README exists in eight languages: a change to the text is made in all eight files, and the sections shared with other repositories are written by `tools/readme_sections.py` of URTC-COMMON.
* A change to the CAN protocol starts in URTC-COMMON (`spec/can_protocol.json`) and reaches this repository through the checked copy.
* Do not describe as working on a board what has only been built.
* Report a vulnerability privately: [SECURITY.md](SECURITY.md). Questions, ideas and reports: electrohobby3d@gmail.com ([SUPPORT.md](SUPPORT.md)).

## 👤 AUTHOR

**JuanenRac (Electro Hobby 3D)** · electrohobby3d@gmail.com

## 📜 LICENSE

GPL-3.0-or-later - see [LICENSE](LICENSE).
