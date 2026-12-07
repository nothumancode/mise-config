"""Generate JSON schemas for helix's config.toml and languages.toml.

Tombi (the TOML LSP) reads them through the `#:schema` line at the top of each
file: completion, hover docs and validation. Neither SchemaStore nor helix
publishes one. The option tables below follow the Rust structs of the helix
release (helix-view/src/editor.rs, helix-core/src/syntax/config.rs, ...); the
command, language, language-server and theme lists are read from its source.

After a helix upgrade (`hx --version`), regenerate from the matching source:

  v=$(hx --version | awk '{print $2}'); d=$(mktemp -d)
  curl -sSfL https://github.com/helix-editor/helix/archive/refs/tags/$v.tar.gz | tar xz -C "$d"
  python3 -I generate.py "$d/helix-$v"

then diff the option tables here against that release's book/src/editor.md
and languages.md for new or removed keys.
"""

import json
import pathlib
import re
import sys
import tomllib

SRC = pathlib.Path(sys.argv[1])
OUT = pathlib.Path(__file__).resolve().parent
THEMES_DIR = OUT.parent / "themes"  # user themes, symlinked to ~/.config/helix/themes
VERSION = re.search(r"\d+\.\d+(\.\d+)?", SRC.name)
VERSION = VERSION.group(0) if VERSION else "unknown"


def md_rows(path):
    """Cells of each body row of the markdown table(s) in `path`."""
    for line in path.read_text().splitlines():
        if line.startswith("| `"):
            yield [c.strip() for c in line.strip().strip("|").split(" | ")]


def plain(md):
    return re.sub(r"`+\s*([^`]*?)\s*`+", r"\1", md).strip()


# ------------------------------------------------------------ shared pieces
def obj(props, **kw):
    return {"type": "object", "additionalProperties": False, "properties": props, **kw}


def typed(type_, desc, default=None, **kw):
    s = {"type": type_, **({"description": desc} if desc else {}), **kw}
    if default is not None:
        s["default"] = default
    return s


def boolean(desc, default=None):
    return typed("boolean", desc, default)


def integer(desc, default=None, minimum=0, maximum=None):
    bounds = {k: v for k, v in [("minimum", minimum), ("maximum", maximum)] if v is not None}
    return typed("integer", desc, default, **bounds)


def string(desc, default=None):
    return typed("string", desc, default)


def enum(desc, values, default=None):
    return typed("string", desc, default, enum=values)


def strings(desc, default=None):
    return typed("array", desc, default, items={"type": "string"})


def char(desc, default=None):
    return string(desc, default) | {"minLength": 1, "maxLength": 1}


def open_enum(desc, values):
    """Any string, with `values` offered as completions."""
    return {**({"description": desc} if desc else {}), "anyOf": [{"enum": values}, {"type": "string"}]}


SEVERITIES = ["hint", "info", "warning", "error"]
DIAGNOSTIC_FILTER = SEVERITIES + ["disable"]
CURSOR_KINDS = ["block", "bar", "underline", "hidden"]
WS_RENDER = ["none", "all"]


def soft_wrap(desc):
    return obj({
        "enable": boolean("Whether soft wrapping is enabled.", False),
        "max-wrap": integer("Maximum free space left at the end of the line.", 20, maximum=65535),
        "max-indent-retain": integer("Maximum indentation to carry over when soft wrapping a line.", 40, maximum=65535),
        "wrap-indicator": string("Text inserted before soft wrapped lines, highlighted with `ui.virtual.wrap`. `\"\"` hides it.", "↪ "),
        "wrap-at-text-width": boolean("Soft wrap at `text-width` instead of using the full viewport size.", False),
    }, description=desc)


def auto_pairs(desc):
    return {
        "description": desc,
        "anyOf": [
            {"type": "boolean"},
            {"type": "object", "description": "Opening character = closing character, e.g. `'(' = ')'`.",
             "additionalProperties": {"type": "string", "minLength": 1, "maxLength": 1},
             "propertyNames": {"minLength": 1, "maxLength": 1}},
        ],
    }


def rulers(desc):
    return {"type": "array", "items": {"type": "integer", "minimum": 1, "maximum": 65535}, "description": desc}


def command(desc):
    return obj({"command": string("Program to run."), "args": strings("Its arguments.")},
               description=desc, required=["command"])


# ---------------------------------------------------------------- config.toml
def config_schema():
    static = [{"const": name.strip("`"), "description": plain(desc) + (f" ({plain(keys)})" if plain(keys) else "")}
              for name, desc, keys in md_rows(SRC / "book/src/generated/static-cmd.md")]
    typable = []
    for names, desc in md_rows(SRC / "book/src/generated/typable-cmd.md"):
        names = [n.strip().strip("`") for n in names.split(",")]
        typable.append({"const": names[0], "description": plain(desc)
                        + (f" (aliases: {', '.join(names[1:])})" if names[1:] else "")})
    builtin_themes = sorted(p.stem for p in (SRC / "runtime/themes").glob("*.toml"))
    user_themes = sorted(p.stem for p in THEMES_DIR.glob("*.toml")) if THEMES_DIR.is_dir() else []

    definitions = {
        "command": {
            "description": "A command: static (`move_line_down`), typable with arguments (`:open file.txt`), or a macro (`@miw`).",
            "anyOf": static + typable + [{"type": "string", "pattern": "^[:@]"}],
        },
        "binding": {
            "anyOf": [
                {"$ref": "#/definitions/command"},
                {"type": "array", "description": "Commands run in sequence.", "items": {"$ref": "#/definitions/command"}},
                {"$ref": "#/definitions/keymap"},
            ],
        },
        "keymap": {
            "type": "object",
            "description": "Key (`a`, `A-x`, `C-S-tab`, `space`, `ret`, `esc`, `\"{\"`, ...) = command, list of commands, or a nested keymap (a minor mode).",
            "additionalProperties": {"$ref": "#/definitions/binding"},
        },
    }

    statusline_elements = [
        "mode", "spinner", "file-base-name", "file-name", "file-absolute-path",
        "file-modification-indicator", "read-only-indicator", "file-encoding",
        "file-line-ending", "file-indent-style", "file-type", "diagnostics",
        "workspace-diagnostics", "selections", "primary-selection-length", "position",
        "separator", "position-percentage", "total-line-numbers", "spacer",
        "version-control", "register",
    ]

    def elements(desc, default):
        return {"type": "array", "description": desc, "default": default,
                "items": {"enum": statusline_elements}}

    severities = {"type": "array", "items": {"enum": SEVERITIES}, "default": ["warning", "error"]}
    gutter_types = {"type": "array", "items": {"enum": ["diagnostics", "line-numbers", "spacer", "diff"]},
                    "default": ["diagnostics", "spacer", "line-numbers", "spacer", "diff"]}

    editor = obj({
        "scrolloff": integer("Number of lines of padding around the edge of the screen when scrolling.", 5),
        "mouse": boolean("Enable mouse mode.", True),
        "default-yank-register": char("Default register used for yank/paste.", '"'),
        "middle-click-paste": boolean("Middle click paste support.", True),
        "scroll-lines": integer("Number of lines to scroll per scroll wheel step.", 3, minimum=None),
        "shell": strings("Shell to use when running external commands.", ["sh", "-c"]),
        "line-number": enum("Line number display: `absolute` shows each line's number, `relative` the distance from the current line (absolute when unfocused or in insert mode).", ["absolute", "relative"], "absolute"),
        "cursorline": boolean("Highlight all lines with a cursor.", False),
        "cursorcolumn": boolean("Highlight all columns with a cursor.", False),
        "continue-comments": boolean("Add a line comment token when you create a new line inside a comment.", True),
        "gutters": {
            "description": "Gutters to display, as a list or as a table with `layout` and per-gutter options. `diagnostics` also includes breakpoints; 1-width padding is inserted if gutters is non-empty.",
            "anyOf": [
                gutter_types,
                obj({
                    "layout": gutter_types | {"description": "The gutters to display, in order."},
                    "line-numbers": obj({"min-width": integer("The minimum number of characters to use.", 3)}),
                }),
            ],
        },
        "auto-completion": boolean("Enable automatic pop up of auto-completion.", True),
        "path-completion": boolean("Enable filepath completion: files and directories for an existing path at the cursor, absolute or relative to the document or working directory.", True),
        "auto-format": boolean("Enable automatic formatting on save.", True),
        "idle-timeout": integer("Time in milliseconds since last keypress before idle timers trigger.", 250),
        "completion-timeout": integer("Time in milliseconds after typing a word character before completions are shown; 5 for instant.", 250),
        "preview-completion-insert": boolean("Apply the completion item instantly when selected.", True),
        "completion-trigger-len": integer("The min-length of word under cursor to trigger autocompletion.", 2, maximum=255),
        "completion-replace": boolean("Completions always replace the entire word, not just the part before the cursor.", False),
        "auto-info": boolean("Display info boxes.", True),
        "true-color": boolean("Override automatic detection of terminal truecolor support (false negatives).", False),
        "undercurl": boolean("Override automatic detection of terminal undercurl support (false negatives).", False),
        "rulers": rulers("Column positions at which to display rulers. Overridden by a language's `rulers` in languages.toml.") | {"default": []},
        "bufferline": enum("Show open buffers in a line at the top: `always`, `never`, or `multiple` (only when more than one buffer is open).", ["never", "always", "multiple"], "never"),
        "color-modes": boolean("Color the mode indicator by mode.", False),
        "text-width": integer("Maximum line length. Used for `:reflow` and soft-wrapping if `soft-wrap.wrap-at-text-width` is set.", 80),
        "workspace-lsp-roots": strings("Directories relative to the workspace root that are treated as LSP roots. Should only be set in `.helix/config.toml`.", []),
        "default-line-ending": enum("Line ending for new documents. `native` is `crlf` on Windows, otherwise `lf`.", ["native", "lf", "crlf", "ff", "cr", "nel"], "native"),
        "insert-final-newline": boolean("Insert a trailing line-ending on write if missing.", True),
        "atomic-save": boolean("Write documents atomically. Prevents data loss if interrupted while writing, but may confuse some file watchers.", True),
        "trim-final-newlines": boolean("Remove line-endings after the final one on write.", False),
        "trim-trailing-whitespace": boolean("Remove whitespace preceding line endings on write.", False),
        "popup-border": enum("Draw border around `popup`, `menu`, `all`, or `none`.", ["none", "all", "popup", "menu"], "none"),
        "indent-heuristic": enum("How the indentation of a new line is computed: `simple` copies the previous line's, `tree-sitter` uses the syntax tree, `hybrid` combines both.", ["simple", "tree-sitter", "hybrid"], "hybrid"),
        "jump-label-alphabet": string("Characters used for the two-character jump labels (`gw`), most used first. No duplicates.", "abcdefghijklmnopqrstuvwxyz"),
        "end-of-line-diagnostics": enum("Minimum severity of diagnostics rendered at the end of the line; `disable` turns them off.", DIAGNOSTIC_FILTER, "disable"),
        "clipboard-provider": {
            "description": "API for clipboard interaction (default: detected from platform and environment), or custom commands.",
            "anyOf": [
                {"enum": ["pasteboard", "wayland", "x-clip", "x-sel", "win32-yank", "tmux", "windows", "termux", "termcode", "none"]},
                obj({"custom": obj({
                    "yank": command("Command that prints the clipboard (contents on stdout)."),
                    "paste": command("Command that sets the clipboard (contents on stdin)."),
                    "yank-primary": command("Like `yank`, for the primary selection."),
                    "paste-primary": command("Like `paste`, for the primary selection."),
                }, required=["yank", "paste"])}, required=["custom"]),
            ],
        },
        "editor-config": boolean("Read settings from EditorConfig files.", True),
        "auto-pairs": auto_pairs("Automatic insertion of pairs: `true`, `false`, or a table of pairs. Default pairs: (){}[]''\"\"``."),
        "auto-save": {
            "description": "Auto save. `true`/`false` is shorthand for `focus-lost`.",
            "anyOf": [
                {"type": "boolean"},
                obj({
                    "focus-lost": boolean("Save when focus moves away from Helix (needs terminal focus events).", False),
                    "after-delay": obj({
                        "enable": boolean("Save after `timeout` milliseconds since the last edit.", False),
                        "timeout": integer("Time in milliseconds since last edit before the auto save timer triggers.", 3000),
                    }),
                }),
            ],
        },
        "statusline": obj({
            "left": elements("Elements aligned to the left.", ["mode", "spinner", "file-name", "read-only-indicator", "file-modification-indicator"]),
            "center": elements("Elements aligned to the middle.", []),
            "right": elements("Elements aligned to the right.", ["diagnostics", "selections", "register", "position", "file-encoding"]),
            "separator": string("String for the `separator` element.", "│"),
            "mode": obj({
                "normal": string("Text of the `mode` element in normal mode.", "NOR"),
                "insert": string("Text of the `mode` element in insert mode.", "INS"),
                "select": string("Text of the `mode` element in select mode.", "SEL"),
            }),
            "diagnostics": severities | {"description": "Severities counted by the `diagnostics` element (current buffer)."},
            "workspace-diagnostics": severities | {"description": "Severities counted by the `workspace-diagnostics` element."},
        }, description="Statusline elements and labels."),
        "lsp": obj({
            "enable": boolean("Enable LSP integration. `false` disables language servers regardless of language settings.", True),
            "display-messages": boolean("Display LSP `window/showMessage` messages below the statusline.", True),
            "display-progress-messages": boolean("Display LSP progress messages below the statusline.", False),
            "auto-signature-help": boolean("Enable automatic popup of signature help (parameter hints).", True),
            "display-inlay-hints": boolean("Display inlay hints (may also need enabling in the language server's config).", False),
            "inlay-hints-length-limit": integer("Maximum displayed length of inlay hints. Unset by default.", minimum=1, maximum=255),
            "display-color-swatches": boolean("Show color swatches next to colors.", True),
            "display-signature-help-docs": boolean("Display docs under the signature help popup.", True),
            "snippets": boolean("Enable snippet completions (needs `:lsp-restart` after `:config-reload`).", True),
            "goto-reference-include-declaration": boolean("Include the declaration in the goto references popup.", True),
        }),
        "terminal": command("External terminal for commands that open one (default: detected, e.g. tmux `split-window`)."),
        "cursor-shape": obj({
            "normal": enum("Cursor shape in normal mode.", CURSOR_KINDS, "block"),
            "insert": enum("Cursor shape in insert mode.", CURSOR_KINDS, "block"),
            "select": enum("Cursor shape in select mode.", CURSOR_KINDS, "block"),
        }, description="Cursor shape per mode (only the primary cursor changes shape)."),
        "file-picker": obj({
            "hidden": boolean("Ignore hidden files.", True),
            "follow-symlinks": boolean("Follow symlinks instead of ignoring them.", True),
            "deduplicate-links": boolean("Ignore symlinks that point at files already shown in the picker.", True),
            "parents": boolean("Read ignore files from parent directories.", True),
            "ignore": boolean("Read `.ignore` files.", True),
            "git-ignore": boolean("Read `.gitignore` files.", True),
            "git-global": boolean("Read the global gitignore (git's `core.excludesfile`).", True),
            "git-exclude": boolean("Read `.git/info/exclude` files.", True),
            "max-depth": integer("Maximum depth to recurse. Unset by default."),
        }, description="What the file picker and global search show."),
        "search": obj({
            "smart-case": boolean("Case-insensitive unless the pattern contains upper case characters.", True),
            "wrap-around": boolean("Wrap around after the last match.", True),
        }),
        "whitespace": obj({
            "render": {
                "description": "Render whitespace: `all`, `none`, or a table per character kind.",
                "anyOf": [
                    {"enum": WS_RENDER},
                    obj({k: enum(f"Render {k}.", WS_RENDER) for k in ["default", "space", "nbsp", "nnbsp", "tab", "newline"]}),
                ],
                "default": "none",
            },
            "characters": obj({
                "space": char("Space.", "·"), "nbsp": char("Non-breaking space.", "⍽"),
                "nnbsp": char("Narrow non-breaking space.", "␣"),
                "tab": char("Tab.", "→"), "newline": char("Line ending.", "⏎"),
                "tabpad": char("Fills the rest of a tab's width after `tab`.", " "),
            }, description="Characters used to render whitespace."),
        }),
        "indent-guides": obj({
            "render": boolean("Render indent guides.", False),
            "character": char("Character used to render the indent guide.", "│"),
            "skip-levels": integer("Number of indent levels to skip.", 0, maximum=255),
        }),
        "soft-wrap": soft_wrap("Soft wrapping of lines that exceed the view width."),
        "smart-tab": obj({
            "enable": boolean("With non-whitespace left of the cursor, tab runs `move_parent_node_end` instead of inserting a tab.", True),
            "supersede-menu": boolean("Smart tab takes precedence over cycling menu items with tab.", False),
        }),
        "inline-diagnostics": obj({
            "cursor-line": enum("Minimum severity shown inline on the cursor line; `disable` for none.", DIAGNOSTIC_FILTER, "disable"),
            "other-lines": enum("Minimum severity shown inline on other lines; `disable` for none.", DIAGNOSTIC_FILTER, "disable"),
            "min-diagnostic-width": integer("Minimum width of an inline diagnostic.", 40, maximum=65535),
            "prefix-len": integer("Number of horizontal bars `─` before the diagnostic text.", 1, maximum=65535),
            "max-wrap": integer("Like `soft-wrap.max-wrap`, for diagnostics.", 20, maximum=65535),
            "max-diagnostics": integer("Maximum number of diagnostics rendered inline per line.", 10),
        }),
    }, description="Editor options (`[editor]`).")

    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "title": "Helix config.toml",
        "description": f"Helix {VERSION} editor config (~/.config/helix/config.toml, .helix/config.toml). Generated by generate.py.",
        "definitions": definitions,
        **obj({
            "theme": open_enum("Theme name: a built-in theme or a file in the themes directory (without `.toml`).",
                               user_themes + [t for t in builtin_themes if t not in user_themes]),
            "editor": editor,
            "keys": obj({mode: {"$ref": "#/definitions/keymap"} for mode in ["normal", "insert", "select"]},
                        description="Key remapping per mode."),
        }),
    }


# ------------------------------------------------------------- languages.toml
def languages_schema():
    builtin = tomllib.loads((SRC / "languages.toml").read_text())
    language_names = sorted(lang["name"] for lang in builtin["language"])
    server_names = sorted(builtin["language-server"])
    grammar_names = sorted(g["name"] for g in builtin["grammar"])
    features = [
        "format", "goto-declaration", "goto-definition", "goto-type-definition", "goto-reference",
        "goto-implementation", "signature-help", "hover", "document-highlight", "completion",
        "code-action", "workspace-command", "document-symbols", "workspace-symbols", "diagnostics",
        "rename-symbol", "inlay-hints", "document-colors",
    ]
    server_name = open_enum("A language server defined in `[language-server]`.", server_names)
    feature_list = {"type": "array", "uniqueItems": True, "items": {"enum": features}}
    block_comment = obj({"start": string("e.g. `/*`"), "end": string("e.g. `*/`")}, required=["start", "end"])

    language = obj({
        "name": open_enum("The name of the language. A built-in name changes that language (merged with the defaults).", language_names),
        "language-id": string("The language-id sent to language servers (LSP TextDocumentItem), e.g. `typescriptreact`."),
        "scope": string("TextMate-style scope, usually `source.<name>` or `text.<name>`."),
        "injection-regex": string("Regex tested against a language name for language injections."),
        "file-types": {
            "type": "array",
            "description": "File extensions (or full file names), or `{ glob = \"...\" }` matched against the full path. Globs win over extensions.",
            "items": {"anyOf": [{"type": "string"}, obj({"glob": string("Unix-style path glob; `*/` is prepended unless absolute or starting with a glob.")}, required=["glob"])]},
        },
        "shebangs": strings("Interpreters from the shebang line, e.g. `[\"sh\", \"bash\"]`."),
        "roots": strings("Marker files for finding the workspace root, e.g. `Cargo.lock`."),
        "auto-format": boolean("Format this language on save.", False),
        "diagnostic-severity": enum("Minimal severity of diagnostics to display.", SEVERITIES, "hint"),
        "comment-tokens": {"description": "Line comment token(s); the first is used for commenting.",
                           "anyOf": [{"type": "string"}, {"type": "array", "items": {"type": "string"}}]},
        "comment-token": {"description": "Alias of `comment-tokens`.",
                          "anyOf": [{"type": "string"}, {"type": "array", "items": {"type": "string"}}]},
        "block-comment-tokens": {"description": "Block comment token pair(s); the first is used for commenting.",
                                 "anyOf": [block_comment, {"type": "array", "items": block_comment}]},
        "indent": obj({
            "tab-width": integer("Number of columns a tab is rendered as.", minimum=1, maximum=16),
            "unit": string("Text inserted when indenting, e.g. `\"  \"` or `\"\\t\"`."),
        }, required=["tab-width", "unit"]),
        "language-servers": {
            "type": "array",
            "description": "Language servers for this language, in priority order. Entries are names, or tables limiting the features used.",
            "items": {"anyOf": [
                server_name,
                obj({
                    "name": server_name,
                    "only-features": feature_list | {"description": "Use only these features of this server."},
                    "except-features": feature_list | {"description": "Use all features of this server except these."},
                }, required=["name"]),
            ]},
        },
        "grammar": open_enum("The tree-sitter grammar to use (default: `name`).", grammar_names),
        "formatter": command("Formatter (stdin to stdout); takes precedence over the language server. `%{buffer_name}` expands in args."),
        "soft-wrap": soft_wrap("Overrides `editor.soft-wrap`."),
        "text-width": integer("Maximum line length for `:reflow` and soft-wrap at text width (default: `editor.text-width`)."),
        "rulers": rulers("Overrides `editor.rulers`."),
        "path-completion": {"type": "boolean", "description": "Overrides `editor.path-completion`."},
        "workspace-lsp-roots": strings("Directories relative to the workspace root that are treated as LSP roots. Should only be set in `.helix/languages.toml`."),
        "persistent-diagnostic-sources": strings("LSP diagnostic sources assumed unchanged when the server resends the same diagnostics (e.g. recomputed on save)."),
        "auto-pairs": auto_pairs("Overrides `editor.auto-pairs` (unless that is `false`)."),
        "debugger": obj({
            "name": string("Debug adapter name."),
            "transport": enum("How to talk to the adapter (`tcp` needs `port-arg`).", ["stdio", "tcp"]),
            "command": string("Adapter command."),
            "args": strings("Adapter arguments."),
            "port-arg": string("Argument that passes the port, with `{}` as placeholder (tcp)."),
            "templates": {"type": "array", "items": obj({
                "name": string("Template name."),
                "request": enum("DAP request.", ["launch", "attach"]),
                "completion": {"type": "array", "description": "Prompts for the template's `{0}`, `{1}`, ... placeholders.", "items": {"anyOf": [
                    {"type": "string"},
                    obj({"name": string("Prompt label."), "completion": enum("Completion source.", ["filename", "directory"]),
                         "default": string("Default value.")}),
                ]}},
                "args": {"type": "object", "description": "DAP request arguments.", "additionalProperties": {"anyOf": [
                    {"type": "string"}, {"type": "boolean"}, {"type": "array", "items": {"type": "string"}}]}},
            }, required=["name", "request", "args"])},
            "quirks": obj({"absolute-paths": boolean("The adapter needs absolute paths.", False)}),
        }, description="Debug adapter (DAP) configuration."),
    }, required=["name"])

    language_server = obj({
        "command": string("The language server binary (name in `$PATH` or path)."),
        "args": strings("Arguments for the binary."),
        "config": {"type": "object", "additionalProperties": True,
                   "description": "Initialization options, also served via workspace/configuration (`format` sub-table: extra formatting options)."},
        "timeout": integer("Maximum time a request may take, in seconds.", 20),
        "environment": {"type": "object", "description": "Environment variables for the server.", "additionalProperties": {"type": "string"}},
        "required-root-patterns": strings("Globs looked for in the working directory; the server starts only if one matches."),
    })

    grammar = obj({
        "name": string("The name of the tree-sitter grammar."),
        "source": {"description": "Where to fetch the grammar from.", "anyOf": [
            obj({
                "git": string("Git remote URL."),
                "rev": string("Revision (commit hash or tag) to fetch."),
                "subpath": string("Path within the repository to build (for repositories with several grammars)."),
            }, required=["git", "rev"]),
            obj({"path": string("Local grammar directory.")}, required=["path"]),
        ]},
    }, required=["name", "source"])

    grammar_list = {"type": "array", "uniqueItems": True, "items": open_enum("", grammar_names)}
    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "title": "Helix languages.toml",
        "description": f"Helix {VERSION} language config (~/.config/helix/languages.toml, .helix/languages.toml), merged with the built-in one. Generated by generate.py.",
        **obj({
            "use-grammars": {"description": "Grammars fetched/built by `hx --grammar fetch|build` (must come before the `[[language]]`/`[[grammar]]` sections).",
                             "anyOf": [obj({"only": grammar_list}, required=["only"]), obj({"except": grammar_list}, required=["except"])]},
            "language": {"type": "array", "description": "Language configurations, merged by `name` with the built-in ones.", "items": language},
            "language-server": {"type": "object", "description": "Language server definitions, referenced from `language-servers`.",
                                "propertyNames": open_enum("", server_names),
                                "additionalProperties": language_server},
            "grammar": {"type": "array", "description": "Tree-sitter grammar sources.", "items": grammar},
        }),
    }


for name, schema in [("config", config_schema()), ("languages", languages_schema())]:
    path = OUT / f"{name}.schema.json"
    path.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {path}")
