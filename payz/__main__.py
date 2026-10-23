"""CLI + loopback console. Dispose is allow (Ask + kernel send), not a public send."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .console import serve
from .kernel import Grant, Kernel, Propose
from .world import StubWorld

DIR = Path.home() / ".payz"
TAPE = DIR / "tape.jsonl"
STATE = DIR / "state.json"


def load(mode: str) -> Kernel:
    DIR.mkdir(parents=True, exist_ok=True)
    k = Kernel(TAPE, StubWorld(mode))
    if STATE.exists():
        k.load_state(json.loads(STATE.read_text()))
    return k


def save(k: Kernel) -> None:
    STATE.write_text(json.dumps(k.dump_state()))


def main() -> None:
    p = argparse.ArgumentParser(prog="payz")
    p.add_argument("--world", default="ack", choices=("ack", "drop", "refuse"))
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8787)
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("grant")
    g.add_argument("--to", required=True)
    g.add_argument("--cents", type=int, required=True)
    g.add_argument("--uses", type=int, default=1)

    pr = sub.add_parser("propose")
    pr.add_argument("--to", required=True)
    pr.add_argument("--cents", type=int, required=True)
    pr.add_argument("--merchant", default="")
    pr.add_argument("--currency", default="USD")
    pr.add_argument("--by", default="human", choices=("human", "model"))

    sub.add_parser("ask")
    sub.add_parser("allow")
    sub.add_parser("log")
    sub.add_parser("serve")

    ins = sub.add_parser("inspect")
    ins.add_argument("--id", type=int, required=True)
    ins.add_argument(
        "--simulate-remote",
        choices=("yes", "no", "unknown"),
        default=None,
        help="stub only: set remote truth, then inspect",
    )

    args = p.parse_args()
    k = load(args.world)
    if args.cmd == "serve":
        serve(k, host=args.host, port=args.port, save=lambda: save(k))
        return
    if args.cmd == "grant":
        out = k.set_grant(Grant(args.to, args.cents, args.uses))
        if out.get("ok"):
            save(k)
        print(json.dumps(out))
        return
    out = {"ok": False, "note": "unknown"}
    if args.cmd == "propose":
        out = k.propose(
            Propose(
                args.to,
                args.cents,
                merchant=args.merchant,
                currency=args.currency,
                by=args.by,
            )
        )
    elif args.cmd == "ask":
        out = k.ask("human")
    elif args.cmd == "allow":
        asked = k.ask("human")
        if not asked.get("ok"):
            out = asked
        else:
            sent = k.send("kernel")
            out = {"ok": sent.get("ok"), "ask": asked, "send": sent}
    elif args.cmd == "log":
        out = {"ok": True, "attempts": k.log()}
    elif args.cmd == "inspect":
        if args.simulate_remote is not None and hasattr(k.world, "settle"):
            flag = {"yes": True, "no": False, "unknown": None}[args.simulate_remote]
            k.world.settle(args.id, flag)
        out = k.inspect(args.id)
    save(k)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
