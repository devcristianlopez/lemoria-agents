"""Command line: accounts --store users.json status <user>."""

import argparse

from .store import Store


def main(argv=None):
    parser = argparse.ArgumentParser(prog="accounts")
    parser.add_argument("--store", default="users.json")
    sub = parser.add_subparsers(dest="command", required=True)
    status = sub.add_parser("status")
    status.add_argument("username")
    args = parser.parse_args(argv)

    store = Store(args.store)
    if args.command == "status":
        record = store.get(args.username)
        print("unknown" if record is None else "ok")
    return 0
