"""Display one page of the presentation guides and the command for the next page."""
import argparse
from pathlib import Path
import shlex
import sys


PACKAGE = Path(__file__).resolve().parents[1]
GUIDES = ("style_guidelines.md", "writing_quality_instructions.md")
DOMAINS = ("finance", "gtm", "consulting")
PAGE_BYTES = 26_000


def guide_pages(paths):
    for path in paths:
        lines = (PACKAGE / path).read_bytes().splitlines(keepends=True)
        first = 0
        size = 0
        for index, line in enumerate(lines):
            if size and size + len(line) > PAGE_BYTES:
                yield path, first + 1, index, b"".join(lines[first:index])
                first = index
                size = 0
            size += len(line)
        if size:
            yield path, first + 1, len(lines), b"".join(lines[first:])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--domain", nargs="+", choices=DOMAINS, default=[], help="Include the guides for the work the presentation covers.")
    parser.add_argument("--template", action="store_true", help="Include template following for an existing deck or supplied template.")
    parser.add_argument("--include-skill", action="store_true", help="Include the full main skill after the guides when its first read was truncated.")
    parser.add_argument("--page", type=int, default=1)
    args = parser.parse_args()
    domains = list(dict.fromkeys(args.domain))
    paths = [*GUIDES, *(f"domain_guidance/{domain}.md" for domain in domains)]
    if args.template:
        paths.append("references/template_following.md")
    if args.include_skill:
        paths.append("SKILL.md")
    pages = list(guide_pages(paths))
    if not 1 <= args.page <= len(pages):
        parser.error(f"Choose a page from 1 to {len(pages)}.")
    path, start, end, body = pages[args.page - 1]
    print(f"Page {args.page} of {len(pages)} | {path} | lines {start}–{end}", flush=True)
    sys.stdout.buffer.write(body)
    sys.stdout.buffer.flush()
    command = [sys.executable, str(Path(__file__).resolve())]
    if domains:
        command.extend(["--domain", *domains])
    if args.template:
        command.append("--template")
    if args.include_skill:
        command.append("--include-skill")
    command.append("--page")
    if args.page < len(pages):
        print(f"\nRead page {args.page + 1} of {len(pages)} in a new tool response with an 8,000-token output budget:")
        print(shlex.join([*command, str(args.page + 1)]))
    else:
        print("\nEnd of required guides.")


if __name__ == "__main__":
    main()
