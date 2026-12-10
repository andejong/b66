from __future__ import annotations

import argparse
import sys
from pathlib import Path

from b66 import bundle, evidence, manual, resources, server, sheets


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="b66")
    sub = parser.add_subparsers(dest="command", required=True)

    build = sub.add_parser("build", help="write guides.json and the offline stamp")
    build.add_argument("--check", action="store_true", help="write nothing, exit 1 when something would change")

    pdf = sub.add_parser("pdf", help="render the checklists to HTML and PDF")
    pdf.add_argument("--pdf", type=Path)
    pdf.add_argument("--html-only", action="store_true", help="write the HTML page and stop")
    pdf.add_argument("--fit", action="store_true", help="print the largest @font at which each checklist fits one page")

    refs = sub.add_parser("refs", help="check page references against the evidence files")
    refs.add_argument("--show", action="store_true", help="also print the rows that pass")
    refs.add_argument("--draft", nargs=2, type=Path, metavar=("GUIDE", "EVIDENCE"),
                      help="check one guide file outside the repo against its evidence file")
    refs.add_argument("--sync", nargs="?", const="", metavar="ADDITIONS",
                      help="first drop the rows whose line is gone and add those in ADDITIONS, "
                           "a file of lines 'fragment || page || phrase'")

    manual.add_arguments(sub.add_parser("manual", help="look up text in the manual"))

    copy = sub.add_parser("resources", help="copy the listed documents into the app")
    copy.add_argument("--extract", action="store_true", help="also write the text copies used by refs")
    copy.add_argument("--pages", action="store_true", help="also render the pages the guides cite to images")
    copy.add_argument("--index", action="store_true", help="also write the text indexes for the in-app search")

    serve = sub.add_parser("serve", help="serve the web app")
    reach = serve.add_mutually_exclusive_group()
    reach.add_argument("--lan", action="store_true", help="listen on all interfaces")
    reach.add_argument("--host", help="listen on this one address, such as this computer's address on the home network")
    serve.add_argument("--port", type=int, default=8766)

    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            return bundle.run(args.check)
        if args.command == "pdf":
            return sheets.fit() if args.fit else sheets.run(args.pdf, args.html_only)
        if args.command == "refs":
            if args.draft:
                return evidence.run_draft(*args.draft, args.show)
            if args.sync is not None:
                return evidence.run_sync(Path(args.sync) if args.sync else None, args.show)
            return evidence.run(args.show)
        if args.command == "manual":
            return manual.run(args)
        if args.command == "resources":
            return resources.run(args.extract, args.pages, args.index)
        return server.run(args.host or ("0.0.0.0" if args.lan else "127.0.0.1"), args.port)
    except SystemExit as error:
        if isinstance(error.code, str):
            print(error.code, file=sys.stderr)
            return 1
        raise


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
