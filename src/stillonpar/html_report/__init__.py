"""Optional, offline rendering. The normal CLI never needs to load the page assets."""


def output_format(parser, *, html=False):
    formats = ("text", "json", "html") if html else ("text", "json")
    parser.add_argument("--format", choices=formats, default="text")
    if html:
        parser.add_argument("--lang", choices=("en", "zh"),
                            help="Initial language for HTML (default en).")
        parser.add_argument("--include-labels", action="store_true",
                            help="Include local IDs, version and field labels in HTML. "
                                 "Approve these labels before using this option.")


def render(result, language="en", include_labels=False):
    from .document import document
    from .views import project
    return document(project(result, include_labels), language, include_labels)
