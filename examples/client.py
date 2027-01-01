# =============================================================================
# URTC-GATEWAY - examples/client.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""A small client of the gateway: prove the key, ask for the state and send one order that changes nothing (the query of the active tool).

    urtc-gateway run --key-file keys.txt --bus loopback
    python examples/client.py keys.txt controller
"""
from __future__ import annotations

import argparse
import json
import socket

from urtc_gateway import session
from urtc_gateway import urtc_protocol as proto
from urtc_gateway.gateway import sign_auth, sign_message


def _hear(stream, wanted: str) -> dict:
    """The next message of the type asked for; frames of the bus that arrive in between are skipped. A refusal ends the program."""
    while True:
        line = stream.readline()
        if not line:
            raise SystemExit("the gateway closed the connection")
        message = json.loads(line)
        if message["type"] == "refused":
            raise SystemExit(f"refused: {message['code']}")
        if message["type"] == wanted:
            return message


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("key_file")
    parser.add_argument("peer")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    key = session.load_keys(args.key_file)[args.peer]
    with socket.create_connection((args.host, args.port), timeout=5) as conn:
        stream = conn.makefile("rb")

        def say(message: dict) -> None:
            conn.sendall(json.dumps(message).encode("utf-8") + b"\n")

        nonce = bytes.fromhex(_hear(stream, "hello")["nonce"])
        say(sign_auth(key, nonce, args.peer, 1))
        _hear(stream, "authenticated")
        say(sign_message(key, nonce, args.peer, 2, proto.CAN_ID_QUERY_ACTIVE_TOOL, b""))
        say({"type": "status"})
        print(json.dumps(_hear(stream, "status")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
