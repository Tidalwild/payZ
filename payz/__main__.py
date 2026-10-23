"""CLI + loopback console. Dispose is allow (Ask + kernel send), not a public send."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .console import serve
from .kernel import Grant, Kernel, Propose
from .pocket import Pocket
from .world import StubWorld

DIR = Path.home() / ".payz"
TAPE = DIR / "tape.jsonl"
STATE = DIR / "state.json"
LINK_MAP = DIR / "link_map.json"


def load(mode: str) -> Kernel:
    DIR.mkdir(parents=True, exist_ok=True)
    if mode == "link":
        from .world_link import LinkWorld

        world = LinkWorld(live=False, map_path=LINK_MAP)
    elif mode == "link-live":
        from .world_link import LinkWorld

        # Live still requires PAYZ_LINK_LIVE=1 inside LinkWorld.
        world = LinkWorld(live=True, map_path=LINK_MAP)
    else:
        world = StubWorld(mode)
    k = Kernel(TAPE, world)
    if STATE.exists():
        k.load_state(json.loads(STATE.read_text()))
    return k


def save(k: Kernel) -> None:
    STATE.write_text(json.dumps(k.dump_state()))


def main() -> None:
    p = argparse.ArgumentParser(prog="payz")
    p.add_argument(
        "--world",
        default="ack",
        choices=("ack", "drop", "refuse", "link", "link-live"),
        help="ack/drop/refuse stubs; link=recording rail; link-live needs PAYZ_LINK_LIVE=1",
    )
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

    ptr = sub.add_parser("pointer", help="export {ok,pointer} envelope for aioZ cite_from_response")
    ptr.add_argument("--id", type=int, required=True)
    ptr.add_argument(
        "--out",
        default=None,
        help="write envelope JSON to this path (aioZ cite_from_response input)",
    )

    ins = sub.add_parser("inspect")
    ins.add_argument("--id", type=int, required=True)
    ins.add_argument(
        "--simulate-remote",
        choices=("yes", "no", "unknown"),
        default=None,
        help="stub only: set remote truth, then inspect",
    )
    ins.add_argument(
        "--link-status",
        default=None,
        help="recording Link: set spend-request status then inspect "
        "(succeeded|denied|expired|canceled|failed|pending_approval|approved)",
    )

    pk = sub.add_parser("pocket-bind")
    pk.add_argument("--being", required=True)
    pk.add_argument("--machine", required=True)
    pk.add_argument("--cap-cents", type=int, required=True)

    sub.add_parser("pocket-freeze")
    sub.add_parser("pocket-thaw")
    sub.add_parser("pocket")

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
    out: dict = {"ok": False, "note": "unknown"}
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
    elif args.cmd == "pointer":
        from dataclasses import asdict

        from .aioz_adapter import ledger_pointer_from_attempt

        row = next((asdict(a) for a in k.attempts if a.id == args.id), None)
        if row is None:
            out = {"ok": False, "refuse": "missing_attempt"}
        else:
            out = {"ok": True, "pointer": ledger_pointer_from_attempt(row).to_dict()}
        if args.out:
            Path(args.out).write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    elif args.cmd == "inspect":
        if args.link_status is not None and hasattr(k.world, "set_status"):
            k.world.set_status(args.id, args.link_status)
        if args.simulate_remote is not None and hasattr(k.world, "settle"):
            flag = {"yes": True, "no": False, "unknown": None}[args.simulate_remote]
            k.world.settle(args.id, flag)
        out = k.inspect(args.id)
    elif args.cmd == "pocket-bind":
        out = k.bind_pocket(
            Pocket(being_id=args.being, machine_id=args.machine, cap_cents=args.cap_cents)
        )
    elif args.cmd == "pocket-freeze":
        out = k.freeze_pocket()
    elif args.cmd == "pocket-thaw":
        out = k.thaw_pocket("human")
    elif args.cmd == "pocket":
        out = {
            "ok": True,
            "pocket": k.pocket.as_dict() if k.pocket else None,
        }
    save(k)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
