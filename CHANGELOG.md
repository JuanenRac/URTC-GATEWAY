# Changelog

All notable changes to this project are documented here.

## [Unreleased]

- **The speed of the serial port of the adapter can be chosen:** `run --serial-baud` (default 115200, as before).
- The copies of the shared tools are current.

### Added

- **A state message and a proof of the key without a frame:** `{"type":"status"}` and `{"type":"auth"}`, with an example client (`examples/client.py`) and a systemd service file.
- **The log says where the gateway listens;** of a peer without a proven key only the first refusals are written, and a write to the serial port has a limit.

- - The shared code and texts copied from URTC-COMMON are up to date with its latest changes.

### Fixed

- **The nozzle heater is switched off when the peer is lost:** the "off" of the printer head was sent with 5 bytes, a length the board ignores; it is now the 6 bytes that set the heater to 0 and stop the extruder.
- **The stop of the stack passes:** the stop identifier, the status query addressed to a node and what the other heads answer are on the list, and a stop from the bus is not held back by the outbound rate.
- **Switching off is not blocked by the rate limit:** "off" frames and stops have a reserve of their own (`rate.off_hz`, `rate.off_burst`).
- **A lost adapter is said:** the peer gets `bus_error` and the program ends with exit status 3; frames the adapter refuses are counted and said.
- **One program per port on Windows,** and a line that is not of this protocol ends a connection that has not proved a key.
- **The version script writes the file that holds the version** and fails without writing when it is not there.

### Changed

- **The warning for unlocked dangerous identifiers** says that a firmware update cannot be completed through the gateway.
- **Level of evidence: tried on a bench.** 569 tests.

## [0.1.7] - Outputs off and dead connections released when the peer is lost

- **Losing the peer no longer drops what the electromagnet holds:** the switch-off on a lost peer (or a stopped gateway) now leaves the electromagnet as it is and still switches off the rest (`server.keep_magnet_on_peer_loss`, on by default; `false` releases it as before). The emergency stop releases it as before.

- **README:** the options table lists the idle deadline while somebody waits, the connection check, the switch-off on a lost peer and the electromagnet; 544 tests.

- **A dead connection no longer keeps the only place:** the system is asked whether a silent peer is still there (`server.keepalive_s`), and a peer that has sent nothing for `server.idle_timeout_waiting_s` gives the place up when another connection is waiting; a peer that only listens sends `{"type":"ping"}`.

- **Losing the peer switches the outputs off:** when a peer that commanded an output leaves, or the gateway is stopped, the off of every output is sent, the electromagnet, the crimper and long moves included (`server.safe_off_on_peer_loss`, on by default).

- **Screenshots in the README:** pictures of this repository running on made-up sample data, with a caption in each of the eight languages.
- **An identifier, a port and a time of the command line, and an identifier of the configuration file, are read as plain ASCII digits:** `1_0`, `+5`, spaces, a final line break, `0b11`, `1e3` and the digits of other scripts were taken by `int()` and `float()` and are now refused with the usual message.

- **More of the service is tested:** the answer of an SLCAN adapter (carriage return, bell, silence), a connection that cannot be polled, a writer that fails or has nothing to write, a bus that fails, a full queue of a peer that stopped reading (frames dropped and counted, with and without statistics), the key file whose readers cannot be checked and the flags that switch the actuator commands off and on. 13 new tests, deterministic, and the README says 508 tests.

- **README:** the testing section states the current number of tests (544), and the option that keeps the electromagnet says that it is tested against a simulated bus only.

## [0.1.6] - Line limit of the network port, author headers and current shared copies

### Changed

- **The test launchers carry the licence line:** `test.sh` and `test.bat` are taken again from the shared tools, with the same header as in the other family; `tools/devtools.lock.json` holds the new hashes.

- The README now starts with the name and e-mail of the author.

- **The copies of the table of versions are current:** taken again from the shared code after the latest releases.

- **The copies of the table of versions are current:** taken again from the shared code after the latest releases.

- **The line limit of the network port holds wherever the line ends:** a line of more than 4096 bytes whose line end arrived in the same read that passed the limit (up to 5119 bytes) was handed to the gateway; it now ends the connection like any other line that is too long. New tests with a fixed seed cut the network and serial streams at random and feed random messages from a peer without a key.

- **Every source file names its author and contact address:** the header of the source files, scripts and workflows carries `Copyright (C) 2026 JuanenRac (Electro Hobby 3D)` with the address (only that line changes; code of other makers, generated files and the copies of the shared code are left as they are), and `tools/ci_validate.py` runs the new `tools/_file_headers.py`, which fails when a file lacks it (`--fix` writes it). Tests in `tests/test_file_headers.py`.

## [0.1.5] - Current test count, shared-tool lock and a check for paths into user folders

- **The README states the current number of tests:** the badge and the At a glance row of the eight README files say 475, the number the suite collects.

- **The lock of the shared development tools lists the profile path check:** the header of `tools/_profile_paths.py` names this repository, and `tools/devtools.lock.json` carries the line of the file, now one of the shared files, so the check of the shared tools finds an edited copy of it.

- **A versioned file can no longer name the home folder of a person:** `tools/ci_validate.py` runs the new `tools/_profile_paths.py` (the same check as URTC, URTC-FLASHER and URTC-TESTER), which fails when a versioned text file holds a path such as `C:/Users/<name>/...` (with backslashes, or seen from WSL); placeholders such as `x` or `<workspace-root>` are fine. Tests in `tests/test_profile_paths.py`.

- **The lock of the shared development tools follows URTC-DEVTOOLS 0.1.1:** `tools/devtools.lock.json` names the new version and no longer lists `dashboard-dispatch.yml`, which is not a shared file any more.

- **No workflow runs on a timer any more:** the scheduled triggers (and the notice sent to the central dashboard, where there was one) are removed, so GitHub Actions only works on the software of this repository when it changes or when a person starts it.

## [0.1.4] - Sturdier connections, bus warnings said in time and clearer adapter errors

- **Current copies of the shared code:** they are those of version 0.3.6 of the shared code.

- **Current copy of the shared protocol code:** it describes the signed downgrade order on `0x7FD` and the check of a thermal chunk on `0x254`/`0x255`. Nothing this program sends changes.

- **A peer that never proves its key cannot keep the others out:** while another connection is waiting, it is disconnected after 3 seconds (`server.auth_timeout_waiting_s`) instead of 30, again and again.

- **A frame refused by the limit of the whole link no longer spends the token of its identifier.**

- **The warnings of the bus are said while the connection lasts:** they are written to the log when they change (every 10 seconds, `bus_health.report_every_s`), and sent to the peer only if asked (`bus_health.report_to_peer`, off by default). Reading the summary no longer takes them away.

- **An SLCAN adapter that refuses the bit rate or to open the channel stops the program with a message**, instead of going on with whatever speed it had.

- **On Windows the program now checks who can read the key file** (its access list) and warns when other users can, or when it could not check.

- **Four more edges of the service are tested:** old frames are read away from a port that cannot reset, an adapter that is gone is left for the first read, a slow peer gets the whole line when there is no limit, and a peer that takes nothing is given up after the limit.

## [0.1.3] - Oversized configuration numbers refused, bus-fault tests and current shared copies

- **A whole number too large to use is refused when the configuration is read:** it used to end the gateway with a traceback, or be accepted and fail later.

- **A header that is valid but not in the form that sits inside the image is tested as cut:** a standalone header and a signed header placed at the fixed offset of an image are refused with the reason that says so, whatever the switch for images without a header is set to. Two new tests.

- **The coverage floor is raised from 78 to 81 percent (measured 81.7):** the vendored bus-health module is now tested on its own (thresholds from a section, every warning code and its order, short frames, the tap on a transport with and without a read method) and the single-setting flags of `run` (timeouts, forwarding before the key, image-header policy, remembered refusals) are tested against a configuration file.

- **The gateway is tested in front of a bus that misbehaves:** seeded scenarios of the simulated bus of the shared package (frames dropped, repeated, reordered, delayed, lost in bursts, cut short, a silent bus) are put on the way to the bus and on the way back, and the tests check that what reaches the bus is made of frames the gateway let through (cut short at most), that a dangerous, unlisted or malformed frame never reaches it, and that the peer is shown only frames the bus delivered and the gateway lets out. Simulation only; a gateway that let everything through fails them. 80 more tests.

- **The copy of the shared CAN identifiers and protocol is current again:** it takes the reply reason that tells a target refused by the longest pre-heat. Nothing else changes.

## [0.1.2] - Frames, reconnections and refused updates

- **A new peer is not handed the frames of the bus from before it connected:** nobody reads the bus between two connections, so the adapter kept what the bus carried and the next peer received it as if it were current. The pending frames are now discarded when a connection is accepted (the serial adapter and the loopback bus both do it).

- **A peer that connects again no longer gets a new burst:** the rate limits were made anew for each connection, so reconnecting refilled every bucket, the one of the dangerous identifiers included. One set of buckets now serves the bus for as long as the gateway runs, for the frames towards the bus and towards the network. Checked by host tests; nothing here has run against a real board.
- **No error trace when the gateway stops after the serial adapter was unplugged:** closing the bus tried to write to a port that was gone and the program ended with a traceback. The port is now released without it. Checked by host tests.

- **An update cut by a restart before its header was read stays cut:** after a restart the gateway no longer follows such an update, and its remaining data and end frame used to cross unchecked. The updates still waiting for their header are now kept in the state file and come back refused until a new start frame; an update whose header had already been judged goes on. It follows the same switch, `update_image.remember_refused`. Checked by host tests; nothing here has run against a real board.

- **A refused firmware update stays refused after the gateway is restarted:** the refusal was kept only in memory, so after a restart a second end frame reached the board, which was still waiting for it. It is now written to a state file, one per bus, and read back at start; a new start frame clears it, and a file that cannot be read refuses every update until then. `update_image.remember_refused` / `--no-remember-refused` switches it off and `update_image.state_file` / `--update-state-file` chooses the file.
- **A refused firmware update can no longer be completed by sending the end frame again:** the gateway forgot the update when it refused the end frame, so a second one (a retry, or a new connection) reached the board, which was still waiting for it. The update now stays refused until a new start frame, across connections. The board's own check of the image still applies. Checked by host tests; nothing here has run against a real board.

## [0.1.1] - Damaged line rejection, clear errors and an actuator peer list

- **A cut or damaged line of the serial adapter is no longer forwarded:** a frame is taken only when the line carries exactly the bytes it states (plus the time stamp some adapters add) and a standard identifier; a line cut on the way used to cross as a shorter frame. Frames already received are handed out before the port is read again, so a busy bus no longer builds up a growing backlog, and noise without a line end no longer fills the memory.
- **An adapter that goes away ends the connection with a message:** a read error of the bus used to stop the bus reader without a word while the peer stayed connected.
- **Option values the gateway cannot run with are refused when they are read:** a burst below 1, a `dangerous_hz` of 0, a number that is not finite or a port that is not a whole number used to be accepted and then end the service at the first connection or the first dangerous frame. A rate of 0 that switches the rate limit off is now named in the warnings.
- **Files and command lines that used to end in a traceback give a message:** a configuration or key file with a byte-order mark is read, a key file that is not UTF-8 text is refused without showing its content, a port out of range or already in use is reported, and a very deeply nested message is refused like any other bad one.

- **Actuator commands can be limited to named peers:** with `whitelist.allow_actuators` set to false (or `--no-actuators`), the commands that move, heat or switch an output of a head cross only from the peers named in `whitelist.actuator_peers` (`--actuator-peer`), whose name the session proved; the others are refused with the code `actuator` and the start of the program lists who is allowed. The default is true: every peer may send them, as before.

## [0.1.0] - Slow, silent and stalled peers handled by options, the shared rule for dangerous identifiers and a current protocol layer

- **The copy of the common library follows the current one:** the generated frame builders and parsers carry the silence of the master of the emergency stop (limits of 40 and 500 ms) and the eight-byte forms of the optional-function frames; nothing the gateway sends or reads changes.

- **The README lists the queue towards the peer and the test count is current:** the table of the policy has a row for `server.send_queue` (file only, 0 by default; a peer that reads slowly costs the oldest frames, counted as `out_slow_peer`), and the number of tests of the README and of the glance data is the measured one. The README and its seven translations are updated.

- **A peer that reads slowly can cost frames without blocking the bus reader (off by default):** the option `server.send_queue` (0 by default, which writes each frame at once as before) puts the frames of the bus in a queue of that size with one writer of their own; when it is full the oldest frame is dropped and counted as `out_slow_peer` in the summary, a failed write ends the connection as before, and the greeting, the refusals and the answers are still written at once. Tested with a stalled peer.
- **The copy of URTC-COMMON brings the switch that lets an update of a slave board end while a tool is active (the switch stays off):** the generated protocol now names the extended feature bit `ALLOW_UPDATE_ACTIVE_ACTUATOR` (0x02) and its description. Nothing changes on the bus: the gateway never sets the bit.
- **The times of the connection and the bus-before-key option have command-line flags:** `--send-timeout S`, `--auth-timeout S` (0 = no limit; negative or absurd times are refused) and `--forward-bus-before-auth` / `--no-forward-bus-before-auth`, which override the configuration file like the other protection flags. The defaults are unchanged. Tested with the flags, the file and the refusals.

- **The vendored copy of the common library is refreshed:** the protocol layer follows the current catalog again (minimum common version 0.2.8).

## [0.0.9] - Package version follows the project and refreshed shared copies

- **The version the package reports and the README badges are the version of the project:** `__version__` and the badge of the eight READMEs still said 0.0.2 while the manifest and `pyproject.toml` said 0.0.8. Three tests keep the package, the manifest, `pyproject.toml` and the eight badges equal.
- **The copies taken from URTC-COMMON are refreshed:** the protocol layer and the virtual board follow the catalog again (the identifier of the clear-error command, the heater-only layout of 0x170 and the implicit index of the digest chunks), so the comparison of the shared nightly passes.

- **A peer that goes quiet can be disconnected after a time:** the option `server.idle_timeout_s` (0 by default, which keeps the connection as long as the peer stays, as before) ends the connection of a peer that has sent no line for that many seconds. Tested with a quiet peer, a peer that keeps sending, and the default.

- **The rule that tells which identifiers are dangerous is the shared one:** `ids.dangerous_reason` now calls the copy of the common rule (`dangerous_ids.py`, listed in the lock), the same one the test plans of the tester use, so both judge an identifier the same way. The answer for every identifier is unchanged (the existing tests over the table pass as they were).

- **A failed accept no longer ends the gateway:** an error while taking a connection is logged and counted, the loop waits a moment and goes on, and a connection that ends with a socket error counts as dropped; the count is added to the summary logged when a peer closes (`connections_dropped`). Tested with a listening socket whose first accept fails.

- **A stalled peer, a peer that never proves its key and the bus before the key are handled by three options:** `server.send_timeout_s` (30 s by default, 0 = no limit) ends a connection whose peer stops reading, the write is tried in short steps so that the gateway is never held on it, and a failed write towards the peer now ends the whole connection instead of leaving it without its bus reader; `server.auth_timeout_s` (30 s) disconnects a peer that has not sent one valid message with sessions on; `server.forward_bus_before_auth` (false) keeps the frames of the bus from a peer until it proved its key (the health frames are still kept for the judgement of the bus). Without sessions nothing is held back, as before. Loosening any of them is listed in the warnings at start. Tested with stalled and slow sockets, an unauthenticated peer and the options of the file.
- **The security note of the README describes the Ed25519 bootloader:** the main bootloader checks the image against a table of public keys and holds no secret, official releases are signed with the release image-signing key and bench builds trust the public development key; the note no longer speaks of a shared-key HMAC. The eight languages follow.

- **A peer that cannot be written to no longer stops the gateway:** a failed send of the greeting or of a refusal (a peer that sends invalid lines and closes) ends only that connection, which is logged, and the gateway goes on to wait for the next peer. Tested with a connection whose sends fail.

## [0.0.8] - The gateway opens adapters at 1 Mbit/s, warns of a bus that mixes speeds and checks an update against the header inside its image

- **The rate limit and the lists of identifiers are tested at the ends of their ranges:** the burst and the refill of the token buckets, a clock that goes back, a flood of one identifier that must not use the tokens of the others, overrides, the sets of identifiers that cross the gateway never overlapping and being the ones the specification gives, and the table of the documents being the one the code makes.

- **The gateway recognises a bus that mixes speeds by its symptoms:** it keeps the health frames (`0x1B8`) it reads from the bus, and `summary` lists `bus_warnings` (error counters or bus-offs of the heads that are heard, a head named in `bus_health.legacy_heads` as built for 500 kbit/s). The new `bus_health` section of the configuration sets the thresholds (`tec_warn`, `rec_warn`, `bus_off_warn`, whole numbers from 1 to 255) and the list; a bad value is refused like every other option. No change of the protocol.

- **The gateway opens an SLCAN adapter at 1 Mbit/s by default:** `--bitrate` and the adapter class default to the `BITRATE` of the shared specification (the speed of the bus of the tool heads); `--bitrate 500000` stays for early boards. **Compatibility note:** every board and adapter of one bus must run at the same speed (the default is now 1 Mbit/s; early boards run at 500 kbit/s), the trunk should stay under about 25 m at 1 Mbit/s with short stubs and a 120 ohm termination at each end.

- **The copy of the image header module has tests of its own:** every refusal reason of the flat, signed and embedded forms, the seal step, a flipped bit anywhere in a sealed image (fixed seed) and the compatibility switch, so the guard no longer relies on the tests of the repository the copy comes from.

- **The shared document policy check is refreshed:** `tools/_doc_policy.py` and `tools/ci_validate.py` are the current copies, which also fail when a build script changes a version and when a script switches into a virtual environment instead of running its python directly. The build script only reads the project version (raise it with `bump_version.py`), and the build and run scripts run the python of the virtual environment directly.

- **An update that crosses the gateway is checked against the header inside its image:** the gateway follows the start frame (size and hardware) and the first data of a main-board or expansion-slave update, reads the 32-byte header at the fixed offset, and refuses the rest of the update when the header does not hold, states another length than the start frame announced or names another hardware.

- **`update_image.header` (`--image-header`) is the compatibility switch for an image without the header:** `warn` (the default) forwards it and leaves a note in the audit, `accept` forwards it, `require` refuses it; a header that is there is always checked.

- **The Spanish, German, French and European Portuguese README were read for register and wording:** the programs are called the same way in every language (tester, updater, Web Studio), the rate limit is a frequency (cadence in French) and never a bit rate, an address is no longer called a direction in two languages, calques and straight quotes were corrected, and the Related Projects section follows the shared texts.

- **The identity frame of a head and the text of a rate are tested over generated frames with a fixed seed:** what is encoded is read back for every protocol version, a frame of the wrong length or of an older version never declares a rate, an unknown code is never taken for one, and the coverage floor of the continuous check is raised to the value that is measured.

- **The gateway reports the bus speed that the heads declare:** heads of protocol version 2 state in their identity frame (`0x1BB`) the bit rate they were built for. The gateway keeps the last identity frames that it reads from the bus (whatever the policy forwards), lists the distinct declared speeds in `summary()['declared_bus_rates']` and adds the warning `rates_declared_differ`, first of all, when two heads declare different speeds. Heads of older firmware declare nothing and the judgement by symptoms is unchanged. The shared copies of the protocol tables and of the bus-health module are refreshed, with the new `health_info` module. Tested with virtual frames; not tried against a bus with real heads.

## [0.0.7] - Refreshed copy of the shared CAN tables and the manifest names the shared contracts it needs

- **The manifest says which version of the shared contracts it needs:** `min_common` in `urtc.project.json` is the oldest version of URTC-COMMON among the copies this repository carries, the value the updater compares with what is installed (a warning only). `tools/min_common.py` of URTC-COMMON checks it and a new copy brings it up to date.

- **The copy of the CAN identifiers is refreshed and the table of allowed identifiers lists the crash record:** `0x1BC` (ask for the crash record, read-only) is forwarded to the bus and `0x1BD` (its six frames) is forwarded to the clients; nothing else in the policy changes.

- **More tests for the options file, the length rules, the key file, the serial end and the connection loop:** every refused option and override, the limits of the port and of the identifiers, a configuration that round-trips (with a fixed-seed fuzz), the length and fixed-byte rules, each shape of a bad key file, the serial bus against a fake port (bit rate codes, pieces of a frame, malformed lines, a failing write on close) and the connection loop when the bus or the peer fails. The suite has 127 tests.

## [0.0.6] - Refreshed copy of the shared CAN tables: the notes on the signed rotation command in 0x7EC. (and 3 more changes)

- **Refreshed copy of the shared CAN tables:** the notes on the signed rotation command in `0x7EC`.

- **The copy of the CAN protocol module is refreshed:** it now includes the key rotation status frames (operation `05` of `0x7EA` and its seven-byte answer on `0x7EB`). Nothing in this program sends or needs them yet.

- **The repository check compares the manifest with what can be computed:** `tools/ci_validate.py` now also runs the shared `tools/sync_manifests.py` offline, which compares the shipped version, the newest released heading of this changelog, the presence of tests and the claimed level of evidence with the manifest. It is part of the shared set of tools, so the copy is pinned by the lock.
- **The gateway is tried end to end against a virtual board, in the CI:** a test starts the gateway on a local port, connects a peer that signs its frames with a session key, and sends them over an SLCAN bus to the virtual board of URTC-COMMON. A signed version query is answered through the outbound filter; a wrong key, a replayed counter and the order to enter the bootloader are refused and never reach the board, which still answers afterwards; a run of queries is answered or throttled, never lost silently. The CI now checks the shared package out so these tests, and the one that reaches the virtual board directly, no longer skip (`URTC_COMMON_SRC` names the folder anywhere else). The manifest now says `simulator`. No adapter or board has been used.

## [0.0.5] - The full build check compiles only on CI or when allowed: tools/buildtest.py prints BUILDTEST=SKIPPED (exit status 2) for the stacks that compile unless it runs on a CI runner or ALLOWLOCALBUILD=1 says so; the light check is... (and 4 more changes)

- **The full build check compiles only on CI or when allowed:** `tools/build_test.py` prints `BUILD_TEST=SKIPPED` (exit status 2) for the stacks that compile unless it runs on a CI runner or `ALLOW_LOCAL_BUILD=1` says so; the light check is not locked.

- **The generated table of identifiers is rewritten** for the new frames of the bootloader and of the health report.
- **The copy of the shared code is refreshed:** the files taken from URTC-COMMON follow it again (the new frames of the bootloader and of the health report).
- **The build check of the repository is one text for the whole family, with a light mode that CI runs:** `tools/build_test.py` is the same file in every repository of the family (taken from the shared set); what used to differ between its seven variants is data in an optional `tools/build_test.json`. `python tools/build_test.py --check` looks at the manifest, the stack and the files the full check needs and compiles the Python sources, builds and runs nothing, and the baseline step of the workflow now runs it.
- **The copy of the protocol tables knows the new expansion slave and bootloader frames:** the Ed25519 record frames `0x7EC` and `0x21A` and the slave bootloader registers for the rollback counter are in the regenerated tables.
## [0.0.4] - The reply of the tool rack crosses the gateway in one direction only and the lights of Project status follow the evidence of the manifest

- **The reply of the tool rack crosses the gateway in one direction only:** the specification now has the rack frames apart from the messages of the tool head, and the gateway forwards the reply `0x261` from the bus towards the network and refuses it, and the order `0x260`, from the network towards the bus (the identifier list, `docs/ALLOWED_IDS.md` and the shared protocol copy are updated, and a test fixes both directions).
- **The lights of Project status follow the evidence of the manifest:** the manifest says how far the repository has been shown to work (`evidence`: `host-test`, `simulator`, `bench` or `field`) and the validator fails when a light is above what that evidence and the maturity allow (`tools/status_lights.py`), so a green that never ran on real hardware cannot come back.

## [0.0.3] - The nightly CI and the universal README

- **Related Projects lists the URTC family:** the section names the repositories of URTC by group, each with one short line about what it is for, and, in one short line each, the sister projects (independent ecosystems of the same author that share the base and the tools), in the eight languages. It no longer says that URTC is part of another ecosystem.
- **The README follows the universal layout in the eight languages** and now carries what was only in `docs/POLICY.md`: the command line (`policy`, `ids`, `keygen`, `run`), the line protocol of a session, a table of every protection with how to switch it, and the threats the gateway answers. The Architecture and the Repository Structure are drawn from `docs/architecture.json` and `docs/structure.json`.
- **The layout of the README is checked in the CI:** the validator runs `tools/universal_readme_check.py` and lists, as a warning, what differs from the universal layout of the README.
- **Project status is the second section of the README,** right after At a glance, in the eight languages.
- **The full CI runs every night:** a scheduled workflow runs the complete baseline again on the default branch and opens (or updates) one issue when it fails, so a change in a runner image, a toolchain or a pinned dependency is found the next day instead of with the next unrelated change.

## [0.0.2] - The copy of the shared protocol is current and the dev dependencies are closed with hashes and the types are checked

- The test count of the At a glance table is current.
- **The copy of the shared protocol is current:** it now knows `0x222` (the patch companion of the slave version, sent by the board and refused towards it, with an optional third byte), and `docs/ALLOWED_IDS.md` lists it.
- **The dev dependencies are closed with hashes and the types are checked:** `requirements-dev.lock` pins every package the tests need, with the hash of every file (the CI and the build scripts install it with `--require-hashes`, then the project itself without dependencies), and `mypy` runs on `src` in the CI (the shared protocol table is typed where it is read, ten findings fixed, no behaviour changed).
- **The README files carry sections written once in URTC-COMMON:** "Compatibility", in the eight languages, between marker comments before the license heading (`tools/readme_sections.py` of URTC-COMMON writes and checks them; the rest of each README is hand-written as before).
- **A static check on every push:** `ruff.toml` (unused names, exception chaining and syntax errors, the rules the flasher and the tester already ran) and a step of the CI that runs `ruff check .` with a pinned ruff; nothing to fix.
- **The serial bus opens pyserial URLs:** a `--bus` value with `://` (for example `socket://127.0.0.1:7777`, the virtual board of URTC-COMMON or a serial server) is opened with `serial_for_url`; a plain port name opens as before. 4 new tests, one against the virtual board when URTC-COMMON is checked out beside this repository.
- The CI holds the tests to a coverage floor of 66 percent (measured 74; `pytest-cov` and `pyserial` are in the `dev` extra).

## [0.0.1] - A gateway in front of the CAN bus

- First version of the gateway: a program in front of the URTC CAN bus for an installation that cannot keep the bus closed.
- **Identifier list made from the protocol specification**: only the identifiers a host sends cross towards the bus. The dangerous ones (bootloader, update of the expansion slave, erase of the saved state, every persistent setting) are refused unless the operator unlocks them; questions are always allowed. `docs/ALLOWED_IDS.md` is generated and the CI fails when it is out of date.
- **Payload check**: the length and the values of a frame have to be those the specification allows (range, defined values, magic bytes).
- **Rate limit**: a token bucket per identifier and for the whole link, and a harder one for an unlocked dangerous identifier; a limit on the way out too.
- **Session key**: a peer proves it holds a key with an HMAC over a nonce of the connection, a counter and the frame; a recorded frame cannot be replayed in the same connection or in another. A key file is made with `keygen` (owner-only, never overwritten) and a key is never printed.
- **Every protection can be switched off**, from the configuration file or the command line, and the program lists each protection that is off when it starts. Listening on a non-local address without session authentication is refused unless asked for.
- A TCP end (one JSON object per line) and a bus end (an SLCAN serial adapter, or a loopback with nothing on it); the command line has `policy`, `ids`, `keygen` and `run`.
- Tested on the host with fakes and a real local socket; it has not been connected to a CAN bus, an adapter or a board.
