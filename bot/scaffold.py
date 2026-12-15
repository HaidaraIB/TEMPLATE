"""`python -m bot new-feature <name> [--admin]`: generate a feature from `features/_example`.

The example feature is the single source of truth: it's copied and renamed, its `example.*`
locale keys are duplicated as `<name>.*` in every locale file, and the feature is registered
in `FEATURES` (bot/app.py). Everything is validated before anything is written.
"""

import json
import keyword
import re
from dataclasses import dataclass, field
from pathlib import Path

BOT_DIR = Path(__file__).resolve().parent
TEMPLATE_DIR = BOT_DIR / "features" / "_example"
TEMPLATE_NAME = "example"
NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,30}$")
FEATURES_IMPORT_RE = re.compile(r"from bot\.features import \((?P<names>[^)]*)\)")
HOME_ENTRY = "    home.feature,\n"
DOCSTRING_RE = re.compile(r'\A""".*?"""', re.S)

# Exact snippets switched for `--admin`. A missing snippet fails loudly (see _rewrite).
ADMIN_SWAPS = (
    ("@guard()", "@guard(admin=True)"),
    ("Home.USER", "Home.ADMIN"),
    ("user_home_markup", "admin_home_markup"),
    ("user_menu=[MenuItem(", "admin_menu=[MenuItem("),
)


class ScaffoldError(Exception):
    pass


@dataclass(frozen=True)
class Project:
    """Where to write. Defaults to this project; tests point it at a temp copy."""

    features_dir: Path = BOT_DIR / "features"
    locales_dir: Path = BOT_DIR / "locales"
    app_file: Path = BOT_DIR / "app.py"


@dataclass
class Plan:
    """Every file change, computed (and validated) before anything is written."""

    target: Path
    sources: dict[str, str] = field(default_factory=dict)  # file name -> content
    locales: dict[Path, str] = field(default_factory=dict)
    app_source: str = ""


def create_feature(name: str, *, admin: bool = False, project: Project | None = None) -> Path:
    project = project or Project()
    plan = _plan(name, admin=admin, project=project)
    plan.target.mkdir()
    for file_name, content in plan.sources.items():
        (plan.target / file_name).write_text(content, "utf-8")
    for path, content in plan.locales.items():
        path.write_text(content, "utf-8")
    project.app_file.write_text(plan.app_source, "utf-8")
    return plan.target


def _plan(name: str, *, admin: bool, project: Project) -> Plan:
    if not NAME_RE.match(name) or keyword.iskeyword(name):
        raise ScaffoldError(
            f"invalid name {name!r}: use 2-31 chars of lowercase letters, digits and _, "
            "starting with a letter (e.g. orders, support_tickets)"
        )
    target = project.features_dir / name
    if target.exists():
        raise ScaffoldError(f"{target} already exists")

    plan = Plan(target=target)
    for path in sorted(TEMPLATE_DIR.glob("*.py")):
        plan.sources[path.name] = _rewrite(path.read_text("utf-8"), name, admin=admin)
    for path in sorted(project.locales_dir.glob("*.json")):
        plan.locales[path] = _with_locale_keys(path, name)
    if not plan.locales:
        raise ScaffoldError(f"no locale files in {project.locales_dir}")
    plan.app_source = _register(project.app_file.read_text("utf-8"), name)
    return plan


def _title(name: str) -> str:
    return name.replace("_", " ").title()


def _rewrite(source: str, name: str, *, admin: bool) -> str:
    out = DOCSTRING_RE.sub(f'"""{_title(name)} feature."""', source, count=1)
    out = (
        out.replace(f"bot.features._{TEMPLATE_NAME}", f"bot.features.{name}")
        .replace(f'"{TEMPLATE_NAME}.', f'"{name}.')
        .replace(f'"{TEMPLATE_NAME}"', f'"{name}"')
        .replace(f"{TEMPLATE_NAME}_menu_markup", f"{name}_menu_markup")
    )
    if admin:
        for old, new in ADMIN_SWAPS:
            out = out.replace(old, new)
    if f"_{TEMPLATE_NAME}" in out or f'"{TEMPLATE_NAME}' in out:
        raise ScaffoldError("the _example template changed; update bot/scaffold.py to match")
    return out


def _with_locale_keys(path: Path, name: str) -> str:
    data: dict[str, str] = json.loads(path.read_text("utf-8"))
    prefix = f"{TEMPLATE_NAME}."
    template_keys = {k: v for k, v in data.items() if k.startswith(prefix)}
    if not template_keys:
        raise ScaffoldError(f"{path.name} has no {prefix}* keys to copy")
    for key, value in template_keys.items():
        new_key = f"{name}.{key.removeprefix(prefix)}"
        if new_key in data:
            raise ScaffoldError(f"{path.name} already has the key {new_key!r}")
        data[new_key] = value
    # Visible placeholders to translate: the button and the screen title.
    data[f"{name}.btn_menu"] = data[f"{name}.title"] = _title(name)
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def _register(app_source: str, name: str) -> str:
    match = FEATURES_IMPORT_RE.search(app_source)
    if match is None or HOME_ENTRY not in app_source:
        raise ScaffoldError("bot/app.py layout changed; register the feature by hand")
    names = [n.strip() for n in match.group("names").split(",") if n.strip()]
    if name in names:
        raise ScaffoldError(f"{name!r} is already imported in bot/app.py")
    block = "".join(f"    {n},\n" for n in sorted([*names, name]))
    source = app_source.replace(match.group(0), f"from bot.features import (\n{block})", 1)
    # Before `home`, which must stay last (its /start and /admin end conversations).
    return source.replace(HOME_ENTRY, f"    {name}.feature,\n{HOME_ENTRY}", 1)
