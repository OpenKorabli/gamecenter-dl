import argparse
import json
from http.client import HTTPException
from xml.etree.ElementTree import ParseError

from . import Client, SERVICES, download


def main():
    parser = argparse.ArgumentParser(prog="gamecenter-dl")
    parser.add_argument("-b", "--backend", choices=SERVICES, default="wgc")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("games", help="Show available application IDs")
    for action in ("list", "download"):
        sub = commands.add_parser(action)
        sub.add_argument("app_id")
        sub.add_argument("--client-type")
    selection = sub.add_mutually_exclusive_group(required=True)
    selection.add_argument("--part", action="append")
    selection.add_argument("--file", action="append")
    selection.add_argument("--all", action="store_true")
    sub.add_argument("-o", "--output", default=".")
    args = parser.parse_args()
    client = Client(args.backend)
    try:
        if args.command == "games":
            data = client.games()
        else:
            data = client.manifest(args.app_id, args.client_type)
        if args.command != "download":
            print(json.dumps(data, indent=2, ensure_ascii=True))
            return
        wanted = set(args.part or args.file or [])
        files = []
        found = set()
        for patch in data["patches"]:
            for item in patch["files"]:
                key = patch["part"] if args.part else item["name"]
                if args.all or key in wanted:
                    found.add(key)
                    files.append(item)
        if wanted - found or not files:
            parser.error(f"No files for {sorted(wanted - found)}")
        for item in files:
            print(f"Downloading {item['name']} ({item['size']} bytes)", flush=True)
            print(download(item, args.output))
    except (OSError, ValueError, ParseError, HTTPException, KeyError) as exc:
        parser.exit(1, f"gamecenter-dl: {exc}\n")


if __name__ == "__main__":
    main()
