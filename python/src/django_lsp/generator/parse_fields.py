#!/usr/bin/env python3
"""
parse_fields.py

Parses Django's models/fields.txt and models/relations.txt (RST format)
and generates a JSON file containing documentation for model fields.
"""

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

from django_lsp.generator.common import (
    RSTDoc,
    extract_code_example,
    nodes,
    slugify,
)


@dataclass
class DjangoFieldArgument:
    name: str
    description: str = ""
    default: str = ""


@dataclass
class DjangoField:
    name: str
    description: str = ""
    example: str = ""
    docs_url: str = ""
    arguments: list[DjangoFieldArgument] = field(default_factory=list)


def parse_fields_rst(content: str) -> list[DjangoField]:
    """Parse the RST content and extract model fields."""
    doc = RSTDoc(content)
    fields = []

    # Find all class directives (usually fields are classes)
    class_nodes = doc.find_directives("class")

    for node in class_nodes:
        # The signature is the field name and its arguments, as in CharField(max_length=None).
        raw_signature = node["args"][0]
        match = re.match(r"(\w+)(?:\((.*)\))?", raw_signature)
        if not match:
            continue

        field_name = match.group(1)
        if field_name == "Field":
            continue

        # Extract content following this class until the next class or a new section
        # (Using 'class' as the stop directive)
        markdown_content = doc.get_section_content(node, stop_on_directive="class")

        # Example
        example = extract_code_example(doc.directive_body(node, stop_on_directive="class"))

        docs_url = (
            f"https://docs.djangoproject.com/en/stable/ref/models/fields/#{slugify(field_name)}"
        )

        dj_field = DjangoField(
            name=field_name,
            description=markdown_content,
            example=example,
            docs_url=docs_url,
        )

        # Parse specific arguments/attributes for this field
        # In Django docs, these are often .. attribute:: FieldName.arg_name
        # These will be container nodes with directive='attribute'
        assert node.parent is not None, "a directive always has a parent"
        for child in node.parent.findall(nodes.container):
            if child.get("directive") == "attribute":
                arg_sig = child["args"][0]
                if arg_sig.startswith(f"{field_name}."):
                    arg_name = arg_sig.replace(f"{field_name}.", "")
                    arg_desc = doc.get_section_content(child, stop_on_directive="attribute")
                    # Take first paragraph or clean it up
                    if "\n\n" in arg_desc:
                        arg_desc = arg_desc.split("\n\n")[0]

                    dj_field.arguments.append(
                        DjangoFieldArgument(name=arg_name, description=arg_desc)
                    )

        fields.append(dj_field)

    return fields


def parse_common_options(content: str) -> list[DjangoFieldArgument]:
    """Parse common field options (null, blank, etc.)"""
    doc = RSTDoc(content)
    options = []

    # Common options are usually under "Field options" section
    # but they use .. attribute:: Field.arg_name
    attr_nodes = doc.find_directives("attribute")

    for node in attr_nodes:
        sig = node["args"][0]
        if sig.startswith("Field."):
            opt_name = sig.replace("Field.", "")
            opt_desc = doc.get_section_content(node, stop_on_directive="attribute")
            if "\n\n" in opt_desc:
                opt_desc = opt_desc.split("\n\n")[0]

            options.append(DjangoFieldArgument(name=opt_name, description=opt_desc))

    return options


def run(
    input_path: Path,
    output_path: Path | None = None,
    metadata: dict | None = None,
):
    """Run the fields parser with given input and output paths."""
    if not input_path.exists():
        print(f"Error: {input_path} not found.", file=sys.stderr)
        return

    with open(input_path, encoding="utf-8") as f:
        content = f.read()

    fields = parse_fields_rst(content)
    common_options = parse_common_options(content)

    data = {
        "fields": [asdict(f) for f in fields],
        "common_options": [asdict(o) for o in common_options],
    }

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
        output_path.write_text(json_str + "\n", encoding="utf-8")
        print(
            f"Wrote {len(fields)} fields and {len(common_options)} common options to {output_path}",
            file=sys.stderr,
        )
    else:
        print(json_str)


def main():
    parser = argparse.ArgumentParser(description="Parse Django model fields to JSON")
    parser.add_argument(
        "input",
        nargs="?",
        default="docs_cache/models/fields.txt",
        help="Path to fields.txt",
    )
    parser.add_argument(
        "-o",
        "--output",
        default="src/django_lsp/data/fields.json",
        help="Output JSON file",
    )
    args = parser.parse_args()
    run(Path(args.input), Path(args.output) if args.output else None)


if __name__ == "__main__":
    main()
