# Options of the gateway

Every protection is **on by default** and every one can be switched off, in the configuration file and on the command line. A protection that is off, or loosened, is listed as a warning when the program starts (`urtc-gateway policy` shows the same list). The flags of the command line override the file; `--session` and `--no-session` (and the same for the other protections) are alternatives of each other.

| Protection | File section | Switch off | Switch on | What it does |
|---|---|---|---|---|
| Identifier list | `whitelist.enabled` | `--no-whitelist` | `--whitelist` | only the identifiers a host sends (taken from the specification) cross towards the bus |
| Dangerous identifiers | `whitelist.unlock_dangerous` | (default) | `--unlock-dangerous` | the bootloader, the update of the expansion slave, the erase of the saved state and every persistent setting are refused until unlocked |
| Actuator commands | `whitelist.allow_actuators`, `whitelist.actuator_peers` | `--actuators` | `--no-actuators`, `--actuator-peer NAME` | the commands that move, heat or switch an output of a head (every group of the specification except the global, configuration, diagnostics, functional test, thermal camera and bootloader ones) cross from every peer (`true`, the default); with `false` only from the peers named, whose name the session proved, and the rest are refused with the code `actuator` |
| Added / removed identifiers | `whitelist.extra_allow`, `whitelist.deny` | | `--allow-id`, `--deny-id` | add an identifier to the list by hand, or take one out whatever the rest says |
| Payload check | `payload.enabled` | `--no-payload-check` | `--payload-check` | the length and the values of a frame must be those the specification allows |
| Rate limit | `rate.*` | `--no-rate-limit` | `--rate-limit` | a token bucket per identifier and for the whole link, kept across connections (connecting again gives no new burst); `rate.overrides` gives an identifier its own rate and burst |
| Session key | `session.enabled`, `session.key_file` | `--no-session` | `--session`, `--key-file` | a peer proves it holds a key (HMAC with a nonce and a counter) |
| Outbound filter | `outbound.enabled`, `outbound.rate_hz` | `--no-outbound-filter` | `--outbound-filter` | only what a board sends goes towards the network, at a limited rate |
| Open network | `server.allow_open_network` | (default) | `--allow-open-network` | listening on a non-local address without a session key is refused unless asked for |
| Send timeout | `server.send_timeout_s` | (default) | `--send-timeout S` | a message towards the peer that cannot be written for this long (30 s by default, 0 = no limit) ends the connection |
| Authentication deadline | `server.auth_timeout_s` | (default) | `--auth-timeout S` | with sessions, a peer that has not sent one valid message within this time (30 s by default, 0 = no limit) is disconnected |
| Deadline while somebody waits | `server.auth_timeout_waiting_s` | (default) | (file only) | with sessions, while another connection is waiting for the place, a peer that has not proved its key is disconnected after this time (3 s by default, 0 = only the authentication deadline) |
| Warnings of the bus | `bus_health.report_every_s`, `bus_health.report_to_peer` | (default) | (file only) | during a connection the warnings of the bus are looked at this often (10 s by default, 0 = only at the end) and written to the log when they change; with `report_to_peer` (off by default) the peer also gets `{"type": "bus_warnings", "warnings": [...]}` |
| Idle deadline | `server.idle_timeout_s` | (default) | (file only) | a peer that has sent nothing for this long is disconnected (0 = no limit, the default) |
| Idle deadline while somebody waits | `server.idle_timeout_waiting_s` | (default) | (file only) | a peer that has sent nothing for this long gives the place up when another connection is waiting (15 s by default, 0 = only the idle deadline); a peer that only listens sends `{"type":"ping"}` and is answered `{"type":"pong"}` |
| Connection check | `server.keepalive_s` | (default) | (file only) | after this many seconds of silence the system asks whether the peer is still there, so that a cut network ends the connection (10 s by default, 0 = not asked) |
| Switch off on losing the peer | `server.safe_off_on_peer_loss` | (default) | (file only) | when a peer that sent an actuator command leaves, or the gateway is stopped, the dangerous outputs are told to switch off (on by default). Switched off, the electromagnet, the crimper and a long move stay as the peer left them. The hotend fan and the ring light are left as they are |
| Keep the electromagnet | `server.keep_magnet_on_peer_loss` | (default) | (file only) | that switch-off sends nothing to the electromagnet, so that the part it holds is not dropped (on by default); `false` releases it too. An emergency stop releases it as before: the head does that itself. A head with its communication watchdog and release policy on still lets go after a few seconds of host silence |
| Queue towards the peer | `server.send_queue` | (default) | (file only) | frames of the bus wait in a queue of this size for a writer of their own, so a peer that reads slowly costs the oldest frames and not the bus reader (0 = written at once, the default); every dropped frame is counted as `out_slow_peer` |
| Bus before the key | `server.forward_bus_before_auth` | `--no-forward-bus-before-auth` | `--forward-bus-before-auth` | with sessions, frames of the bus are shown to a peer only after it proved its key; `true` shows them from the start (off by default) |
| Refused updates after a restart | `update_image.remember_refused`, `update_image.state_file` | `--no-remember-refused` | `--remember-refused`, `--update-state-file FILE` | a refused update stays refused after a restart of the gateway, until a new start frame |

## The stop, the orders that switch off, and a bus that fails

- **Stop of the stack.** The stop identifier `0x001` and the node-addressed status query (`0x460` and up, status only) are on the list, and what the other heads answer is forwarded to the peer. The way out of a stop (release, alive) counts as an actuator command; a stop does not. The section of [`ALLOWED_IDS.md`](ALLOWED_IDS.md) about the stop of the stack lists the identifiers.
- **Reserve for switching off.** A peer that used up the rate limit can still switch off or stop: every "off" frame and every stop has a budget of its own per identifier (`rate.off_hz` 20 and `rate.off_burst` 10 by default, `off_hz` 0 = no reserve). A stop coming from the bus is never held back by the outbound rate.
- **Adapter refusals.** A frame the adapter answered with an error did not reach the bus: it is counted as `adapter_refused`, logged and said to the peer with `{"type": "adapter_refused", "count": N}`.
- **Bus lost.** When the bus port stops working (an unplugged adapter) the peer gets `{"type": "bus_error"}` and the program ends with exit status 3, so that whatever runs it can start it again.
- **One program per port.** On Windows the port is taken exclusively: a second gateway cannot listen on it too.
- **Lines of another protocol.** Until a peer has proved a key (or when there is no key), a line that is not a JSON object ends the connection, so that the body of a web request cannot reach the bus.
- **No firmware update through the gateway.** Even with the dangerous identifiers unlocked, the rate limit drops the data of an update: use the flasher on the bus.

## The configuration file

A JSON object with the sections above; `schema` is 1. An unknown section or option, a wrong type, a negative or non-finite number, a burst below 1 or a `rate.dangerous_hz` of 0 is an error that says what is wrong (`rate.global_hz` or `rate.per_id_hz` of 0 switches the rate limit off, and the warnings say so). A byte-order mark at the start of the file, as some Windows editors write it, is accepted, in this file and in the key file. Example:

```json
{
  "schema": 1,
  "session": {"enabled": true, "key_file": "keys.txt"},
  "rate": {"per_id_hz": 20, "per_id_burst": 10, "overrides": {"0x160": [5, 2]}},
  "whitelist": {"extra_allow": ["0x1B0"], "deny": []},
  "server": {"host": "127.0.0.1", "port": 8765},
  "update_image": {"header": "warn"}
}
```

## The header inside a firmware image

The identifiers of a firmware update (the main board `0x7F1`/`0x7F2`/`0x7F4`, the expansion slave `0x211`/`0x213`/`0x214`) are dangerous ones, so they cross only with `whitelist.unlock_dangerous`. When they do, the gateway follows each update: the start frame says the size and the hardware, and the first bytes of the data show the 32-byte header that an image built with the header slot sealed carries inside it, at the fixed offset `0x200` (`IMAGE_HEADER.md` of URTC-COMMON). The header must hold (its CRC-32, the form that sits inside the image, no signature trailer), state the size the start frame announced and name the hardware of the start frame. If not, the rest of that update, and its end frame, are refused with the code `bad_image_header`. The update stays refused until a new start frame: a second end frame does not cross, neither on the same connection nor on a later one, because the board is still waiting for it. With `update_image.remember_refused` (on by default; `--no-remember-refused` switches it off, and the program says so at start) the refused updates are also written to a state file, so they stay refused after the gateway is restarted. The updates whose header has not been read yet are written there too: after a restart the first bytes are gone and the header can no longer be checked, so those updates are refused as well, until a new start frame; an update whose header had already been judged goes on. The file is `update_image.state_file` or `--update-state-file FILE`; without one it is one file per bus (named after the port or URL) in the `.urtc-gateway` folder of the home folder, and the `loopback` bus keeps none. A serial port that comes back under another name is another bus, so give the file where that can happen. A file that is there but cannot be read refuses both kinds of update until a new start frame; a file that cannot be written is said in the log and the refusal then lasts as long as the process.

An image with no header follows `update_image.header` (or `--image-header`): `accept` forwards it, `warn` (the default) forwards it and leaves a note in the audit, `require` refuses it. A header that is there is always checked, whatever the switch says.

It is a cut, not a prevention: the bytes before the decision (the first `0x220`) have already crossed, so a refused update starts and never ends; the board installs nothing, and its own verification of the image is what decides what runs. The CRC-32 of the whole image is the board's to check.

## The session

When a peer connects, the gateway sends `{"type": "hello", "nonce": "<hex>", "session": true}`. Every message the peer sends is one JSON object per line:

```json
{"id": 304, "data": "012C", "peer": "controller", "counter": 1, "mac": "<32 hex digits>"}
```

`mac` is the first 16 bytes of HMAC-SHA256, with the key of the peer, over `urtc-gw/1|<nonce>|<counter>|<id as three hex digits>|<data as hex>`. The counter has to grow with every message of the connection; the nonce is new for every connection, so a recorded message is useless later and elsewhere. A connection has one peer. The gateway answers a refused message with `{"type": "refused", "code": "<reason>"}` and sends the frames of the bus as `{"type": "frame", "id": ..., "data": "<hex>"}`.

When it starts, the gateway warns if other users can read the key file: by its mode, or on Windows by its access list (and says so if it could not check).

A serial adapter that answers an error to the bit rate or to the order to open the channel stops the program with a message; one that answers nothing is taken as it is.

`urtc-gateway keygen FILE PEER [PEER ...]` writes a key file with a new random key for each peer (readable by its owner only, never over an existing file) and does not show the keys. Give each peer only its own line.

## What a peer can ask, and the example client

- `{"type": "auth", "peer": ..., "counter": ..., "mac": ...}` proves the key without sending a frame (for a peer that only listens). The MAC is the one of a frame, with `-01` as the identifier and no data, and the counter is shared with the frames. The answer is `{"type": "authenticated"}`.
- `{"type": "status"}` is answered with `{"type": "status", "bus": "open", "to_bus": N, "to_network": N, "refused": {...}, "bus_warnings": [...], "declared_bus_rates": [...]}`, only to a peer that proved its key.
- The log says the address and port at start. Of a peer that has not proved its key, only the first refusals are written; the rest are counted.
- A write to the serial port has a limit of one second; a port that takes nothing ends the gateway as a lost adapter.
- [`examples/client.py`](../examples/client.py) proves a key, sends the query of the active tool and prints the state: `python examples/client.py keys.txt controller`.
- [`urtc-gateway.service`](urtc-gateway.service) runs the gateway under systemd with a user of its own.

## Trying it without a board

The gateway can be run against the virtual board of URTC-COMMON, which answers like the application of a tool head, with no adapter and no board:

```
python -m urtc_common.virtual_board --port 7777        # in URTC-COMMON/src (add it to PYTHONPATH)
urtc-gateway run --key-file gateway.keys --bus socket://127.0.0.1:7777
```

A peer that signs its frames with the session key (`urtc_gateway.gateway.sign_message`) can then send a version query and read the answer. `tests/test_virtual_board_end_to_end.py` does exactly this on every push: a signed query is answered, and a wrong key, a replayed counter and the order to enter the bootloader are refused without reaching the board. The tests find the shared package beside this repository or in the folder named by `URTC_COMMON_SRC`, and are skipped without it. This says nothing about a real adapter, the timing of a real bus or a real board.

## What it does not do

It does not encrypt: the bus is not a secret. It does not stop a peer that holds the key and misbehaves; the list, the payload check and the rate limit are there for that, and the watchdogs of the tool heads. It does not replace the hardware measures of the CAN threat model (an interlock that no frame can close, a closed bus, a stop that cuts power). It has been tried on a bench with a real board over USB-CAN; the forwarding of the stop, the reserve for switching off and the handling of a lost adapter are tested only with fakes.
