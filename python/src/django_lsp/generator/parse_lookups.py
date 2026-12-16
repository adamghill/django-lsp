#!/usr/bin/env python3
"""
parse_lookups.py

Parses Django's querysets.txt (RST format) and generates a JSON file
containing documentation for field lookups.

Usage:
    python scripts/parse_lookups.py querysets.txt > lookups.json
"""

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Optional

from django_lsp.generator.common import (
    RSTDoc,
    extract_code_example,
    section_body,
)


@dataclass
class DjangoLookup:
    name: str
    description: str = ""
    example: str = ""
    docs_url: str = ""


def parse_querysets_rst(content: str) -> List[DjangoLookup]:
    """Parse the RST content and extract field lookups."""
    doc = RSTDoc(content)
    lookups = []

    # Find all fieldlookup targets
    lookup_nodes = doc.find_directives("fieldlookup")
    # Also look for 'lookup' if some versions use that
    lookup_nodes.extend(doc.find_directives("lookup"))

    for node in lookup_nodes:
        lookup_name = node["args"][0]

        section, markdown_content = doc.get_labelled_content(node)
        example = extract_code_example(section_body(section)) if section else ""

        # description (clean up and strip pointers)
        description = markdown_content
        # If there's an "SQL equivalent" section, we might want to keep it or hide it
        # For now, we'll keep it but it might be long.

        docs_url = f"https://docs.djangoproject.com/en/stable/ref/models/querysets/#{lookup_name}"

        lookup = DjangoLookup(
            name=lookup_name,
            description=description,
            example=example,
            docs_url=docs_url,
        )
        lookups.append(lookup)

    return lookups


def run(
    input_path: Path,
    output_path: Optional[Path] = None,
    metadata: Optional[dict] = None,
):
    """Run the lookups parser with given input and output paths."""
    if not input_path.exists():
        print(f"Error: {input_path} not found.", file=sys.stderr)
        return

    with open(input_path, "r", encoding="utf-8") as f:
        content = f.read()

    lookups = parse_querysets_rst(content)
    data = [asdict(lookup) for lookup in lookups]

    # Structure final output with metadata
    output = {
        "sha": metadata.get("sha") if metadata else "unknown",
        "date": metadata.get("date") if metadata else "unknown",
        "url": metadata.get("url") if metadata else "unknown",
        "data": data,
    }

    json_str = json.dumps(output, indent=2, ensure_ascii=False)

    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json_str, encoding="utf-8")
        print(f"Wrote {len(lookups)} lookups to {output_path}", file=sys.stderr)
    else:
        print(json_str)


def main():
    parser = argparse.ArgumentParser(description="Parse Django querysets.txt to JSON")
    parser.add_argument(
        "input",
        nargs="?",
        default="docs_cache/models/querysets.txt",
        help="Path to querysets.txt",
    )
    parser.add_argument(
        "-o",
        "--output",
        default="src/django_lsp/data/lookups.json",
        help="Output JSON file",
    )
    args = parser.parse_args()
    run(Path(args.input), Path(args.output) if args.output else None)


if __name__ == "__main__":
    main()
