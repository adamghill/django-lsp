import re

from docutils import nodes
from docutils.core import publish_doctree
from docutils.parsers.rst import Directive, directives, roles
from docutils.utils import SystemMessage

# Django's docs use Sphinx roles and directives docutils doesn't know; don't report them.
DOCUTILS_SETTINGS = {"report_level": 5}


class RSTDoc:
    """A wrapper around docutils doctree for easier navigation."""

    def __init__(self, content: str):
        self.content = content
        self.doctree = publish_doctree(content, settings_overrides=DOCUTILS_SETTINGS)

    def find_directives(self, name: str) -> list[nodes.container]:
        """Find all nodes created by a specific directive."""
        return [
            node for node in self.doctree.findall(nodes.container) if node.get("directive") == name
        ]

    def get_section_content(
        self,
        node: nodes.Element,
        stop_on_directive: str | None = None,
        skip_titles: bool = True,
    ) -> str:
        """Markdown for a directive's own content and the siblings after it.

        Stops at the next directive of type ``stop_on_directive`` or the next section.
        """
        return self.nodes_to_markdown(
            self.directive_body(node, stop_on_directive), skip_titles=skip_titles
        )

    def get_labelled_content(self, node: nodes.Element) -> tuple[nodes.section | None, str]:
        """Return the section a label directive points at, and that section's own Markdown.

        Label directives (``.. setting::``, ``.. fieldlookup::``) sit before their
        heading, so docutils puts them at the end of the previous section.
        """
        section = labelled_section(node)
        if section is None:
            return None, ""

        return section, self.nodes_to_markdown(section_body(section))

    def nodes_to_markdown(self, body: list[nodes.Node], skip_titles: bool = True) -> str:
        """Convert a list of nodes to Markdown."""
        visitor = self.get_markdown_visitor()
        visitor.skip_titles = skip_titles
        for sub_node in body:
            sub_node.walkabout(visitor)

        return "".join(visitor.output).strip()

    def directive_body(
        self, node: nodes.Element, stop_on_directive: str | None = None
    ) -> list[nodes.Node]:
        """A directive's own children, then the siblings after it up to the next
        directive of type ``stop_on_directive`` or the next section."""
        body = list(node.children)
        parent = node.parent
        if parent is None:
            return body

        for sibling in parent.children[parent.index(node) + 1 :]:
            if isinstance(sibling, nodes.section) or (
                isinstance(sibling, nodes.container)
                and sibling.get("directive") == stop_on_directive
            ):
                break
            body.append(sibling)

        return body

    def get_markdown_visitor(self) -> "RSTToMarkdownVisitor":
        """Get a visitor for converting nodes to Markdown."""
        return RSTToMarkdownVisitor(self.doctree)

    def get_markdown(self, node: nodes.Node | None = None) -> str:
        """Convert a node (or the whole document) to Markdown."""
        target = node or self.doctree
        visitor = self.get_markdown_visitor()
        target.walkabout(visitor)
        return "".join(visitor.output).strip()


LABEL_DIRECTIVES = ("setting", "fieldlookup", "lookup")


def labelled_section(node: nodes.Element) -> nodes.section | None:
    """The section that follows a label directive in document order."""
    section = node.next_node(nodes.section, descend=False, siblings=True, ascend=True)
    return section if isinstance(section, nodes.section) else None


def section_body(section: nodes.section) -> list[nodes.Node]:
    """A section's own content, without its title, subsections or label directives."""
    return [
        child
        for child in section.children
        if not isinstance(child, (nodes.title, nodes.section))
        and not (isinstance(child, nodes.container) and child.get("directive") in LABEL_DIRECTIVES)
    ]


class _AnyOptions(dict):
    """Accepts any directive option (``:noindex:``, ``:module:``) so it is not parsed as content."""

    def __missing__(self, key: str):
        return directives.unchanged

    def __bool__(self) -> bool:
        return True


class GenericDirective(Directive):
    """A generic directive that captures its content and arguments."""

    has_content = True
    optional_arguments = 100
    final_argument_whitespace = True
    option_spec = _AnyOptions()

    def run(self):
        node = nodes.container(self.block_text)
        node["directive"] = self.name
        node["args"] = self.arguments
        self.state.nested_parse(self.content, self.content_offset, node)
        return [node]


def generic_role(name, rawtext, text, lineno, inliner, options=None, content=None):
    """A generic role that captures its text."""
    # Split out display text from target if needed (e.g. :role:`Text <Target>`)
    if content is None:
        content = []
    if options is None:
        options = {}
    match = re.match(r"(.+?)\s*<(.+?)>", text)
    if match:
        display_text = match.group(1).strip()
        target = match.group(2).strip()
    else:
        display_text = text
        target = text

    # Handle Sphinx tilde prefix (e.g. :role:`~module.name`)
    if display_text.startswith("~"):
        display_text = display_text[1:].split(".")[-1]

    node = nodes.inline(rawtext, display_text)
    node["role"] = name
    node["target"] = target
    return [node], []


# Register commonly used Django/Sphinx directives and roles
FOR_REGISTRATION = [
    "setting",
    "fieldlookup",
    "lookup",
    "class",
    "attribute",
    "attr",
    "method",
    "meth",
    "function",
    "func",
    "data",
    "const",
    "term",
    "versionadded",
    "versionchanged",
    "deprecated",
    "admonition",
    "note",
    "warning",
    "tip",
    "important",
    "caution",
    "seealso",
    "tfilter",
    "ref",
    "doc",
    "mod",
    "exc",
]

for name in FOR_REGISTRATION:
    directives.register_directive(name, GenericDirective)
    roles.register_local_role(name, generic_role)


class RSTToMarkdownVisitor(nodes.NodeVisitor):
    """A docutils visitor that converts a node tree to Markdown."""

    def __init__(self, document):
        super().__init__(document)
        self.output = []
        self.in_literal = False
        self.skip_titles = False

    def visit_Text(self, node: nodes.Text):
        text = node.astext()
        # Escape some markdown characters if not in literal
        if not self.in_literal:
            # Only escape if they look like they might be markdown markers
            # but let's be careful not to break everything
            text = text.replace("*", "\\*").replace("_", "\\_")
        self.output.append(text)

    def depart_Text(self, node: nodes.Text):
        pass

    def visit_paragraph(self, node: nodes.paragraph):
        pass

    def depart_paragraph(self, node: nodes.paragraph):
        self.output.append("\n\n")

    def visit_literal(self, node: nodes.literal):
        self.output.append("`")
        self.in_literal = True

    def depart_literal(self, node: nodes.literal):
        self.output.append("`")
        self.in_literal = False

    def visit_literal_block(self, node: nodes.literal_block):
        self.output.append("\n```python\n")
        self.in_literal = True

    def depart_literal_block(self, node: nodes.literal_block):
        self.output.append("\n```\n\n")
        self.in_literal = False

    def visit_title(self, node: nodes.title):
        if self.skip_titles:
            raise nodes.SkipNode
        level = 1
        parent = node.parent
        while parent and not isinstance(parent, nodes.document):
            if isinstance(parent, nodes.section):
                level += 1
            parent = parent.parent
        self.output.append("#" * level + " ")

    def depart_title(self, node: nodes.title):
        self.output.append("\n\n")

    def visit_list_item(self, node: nodes.list_item):
        self.output.append("- ")

    def depart_list_item(self, node: nodes.list_item):
        self.output.append("\n")

    def visit_bullet_list(self, node: nodes.bullet_list):
        pass

    def depart_bullet_list(self, node: nodes.bullet_list):
        self.output.append("\n")

    def visit_inline(self, node: nodes.inline):
        role = node.get("role")
        if not role:
            return

        if role in (
            "setting",
            "lookup",
            "fieldlookup",
            "class",
            "attribute",
            "attr",
            "method",
            "meth",
            "function",
            "func",
            "data",
            "const",
            "term",
            "mod",
            "exc",
        ):
            self.output.append("`")
            self.in_literal = True
        elif role in ("ref", "doc", "tfilter"):
            # These are links in original, but if we don't have the URL mapping,
            # we just show them as emphasized or nested
            self.output.append("[")

    def depart_inline(self, node: nodes.inline):
        role = node.get("role")
        if not role:
            return

        if role in (
            "setting",
            "lookup",
            "fieldlookup",
            "class",
            "attribute",
            "attr",
            "method",
            "meth",
            "function",
            "func",
            "data",
            "const",
            "term",
            "mod",
            "exc",
        ):
            self.output.append("`")
            self.in_literal = False
        elif role in ("ref", "doc", "tfilter"):
            # Try to use target for the link part
            target = node.get("target", "None")
            self.output.append(f"]({target})")

    def visit_reference(self, node: nodes.reference):
        self.output.append("[")

    def depart_reference(self, node: nodes.reference):
        uri = node.get("refuri") or node.get("refid", "None")
        self.output.append(f"]({uri})")

    def visit_target(self, node: nodes.target):
        raise nodes.SkipNode

    def visit_system_message(self, node: nodes.system_message):
        # We generally want to skip system messages in the output
        raise nodes.SkipNode

    def visit_problematic(self, node: nodes.problematic):
        # Problematic nodes contain raw text that failed to parse
        # We should at least show the text
        pass

    def depart_problematic(self, node: nodes.problematic):
        pass

    def visit_comment(self, node: nodes.comment):
        raise nodes.SkipNode

    def visit_container(self, node: nodes.container):
        directive = node.get("directive")

        # Skip certain directives entirely
        skip = ["versionadded", "versionchanged", "deprecated", "seealso"]
        if directive in skip:
            raise nodes.SkipNode

        # For admonitions, we might want to wrap them in an alert-like structure
        # but for now, let's just keep the content
        if directive in (
            "admonition",
            "note",
            "warning",
            "tip",
            "important",
            "caution",
        ):
            # Maybe add a bold label?
            self.output.append(f"**{directive.upper()}:** ")

    def depart_container(self, node: nodes.container):
        pass

    def unknown_visit(self, node: nodes.Node):
        pass

    def unknown_departure(self, node: nodes.Node):
        pass


def rst_to_markdown(rst_content: str) -> str:
    """Convert RST content to Markdown using docutils."""
    if not rst_content.strip():
        return ""
    try:
        doctree = publish_doctree(rst_content, settings_overrides=DOCUTILS_SETTINGS)
        visitor = RSTToMarkdownVisitor(doctree)
        doctree.walkabout(visitor)
        return "".join(visitor.output).strip()
    except SystemMessage:
        return rst_content.strip()


def clean_rst_markup(text: str) -> str:
    """Legacy wrapper for rst_to_markdown."""
    return rst_to_markdown(text)


def extract_code_example(text: str | nodes.Node | list[nodes.Node]) -> str:
    """Return the first non-trivial code block in RST text, a node, or a list of nodes."""
    if isinstance(text, list):
        return next((code for node in text if (code := extract_code_example(node))), "")

    if isinstance(text, str):
        if not text.strip():
            return ""
        try:
            text = publish_doctree(text, settings_overrides=DOCUTILS_SETTINGS)
        except SystemMessage:
            return ""

    for node in text.findall(nodes.literal_block):
        content = node.astext().strip()
        if len(content) > 10:
            return content
    return ""


def slugify(name: str) -> str:
    """Convert a name to a URL slug."""
    return name.lower().replace("_", "-")


def strip_trailing_pointers(text: str) -> str:
    """Remove trailing sentences that point to other documentation sections."""
    patterns = [
        r"The following .* are available.*",
        r"See below for .*",
        r"Example::",
        r"Here's an example with .*",
        r"Here's a setup that .*",
        r"For more info, see .*",
    ]

    for pattern in patterns:
        text = re.sub(rf"\n*{pattern}\s*$", "", text, flags=re.IGNORECASE | re.DOTALL)

    return text.strip()
