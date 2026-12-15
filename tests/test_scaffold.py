"""`python -m bot new-feature`: generated into a temp copy of the project, never the real one."""

import json
import shutil
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

import bot.features
from bot.core import i18n
from bot.scaffold import BOT_DIR, Project, ScaffoldError, create_feature
from tests.conftest import OWNER_ID
from tests.fake_telegram import FakeTelegram
from tests.test_flows import build_app, click, send


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Project]:
    """A throwaway features dir + locales + app.py, importable as `bot.features.<name>`."""
    features = tmp_path / "features"
    features.mkdir()
    shutil.copytree(BOT_DIR / "locales", tmp_path / "locales")
    shutil.copy(BOT_DIR / "app.py", tmp_path / "app.py")
    monkeypatch.setattr(bot.features, "__path__", [*bot.features.__path__, str(features)])
    monkeypatch.setattr(i18n, "LOCALES_DIR", tmp_path / "locales")
    i18n.catalog.cache_clear()
    yield Project(features, tmp_path / "locales", tmp_path / "app.py")
    i18n.catalog.cache_clear()
    for module in [
        m
        for m in sys.modules
        if m.startswith(("bot.features.zz_demo", "bot.features.zz_admin_demo"))
    ]:
        del sys.modules[module]


def test_generates_a_complete_feature(project: Project) -> None:
    target = create_feature("zz_demo", project=project)

    sources = {p.name: p.read_text("utf-8") for p in target.glob("*.py")}
    assert set(sources) == {"__init__.py", "callbacks.py", "keyboards.py", "handlers.py"}
    for name, source in sources.items():
        compile(source, name, "exec")
        assert "example" not in source.lower(), name
    assert 'MENU = "zz_demo.menu"' in sources["callbacks.py"]

    for locale in project.locales_dir.glob("*.json"):
        data = json.loads(locale.read_text("utf-8"))
        assert data["zz_demo.btn_menu"] == "Zz Demo"
        assert "{text}" in data["zz_demo.done"]

    app_source = project.app_file.read_text("utf-8")
    assert "    zz_demo,\n" in app_source
    assert "    zz_demo.feature,\n    home.feature,\n" in app_source  # home stays last


@pytest.mark.parametrize(
    "name", ["Zz Demo", "1orders", "x", "class", "_orders", "zz_demo-list", "a" * 40]
)
def test_rejects_invalid_names(project: Project, name: str) -> None:
    with pytest.raises(ScaffoldError, match="invalid name"):
        create_feature(name, project=project)


def test_refuses_existing_feature_and_writes_nothing(project: Project) -> None:
    create_feature("zz_demo", project=project)
    before = {p: p.read_bytes() for p in [*project.locales_dir.glob("*.json"), project.app_file]}
    with pytest.raises(ScaffoldError, match="already exists"):
        create_feature("zz_demo", project=project)
    assert {p: p.read_bytes() for p in before} == before

    shutil.rmtree(project.features_dir / "zz_demo")  # folder gone but app.py still imports it
    with pytest.raises(ScaffoldError, match="already"):  # leftover locale keys / import
        create_feature("zz_demo", project=project)
    assert not (project.features_dir / "zz_demo").exists()  # validated before writing


@pytest.mark.usefixtures("database")
async def test_generated_user_feature_works(project: Project, tmp_path: Path) -> None:
    create_feature("zz_demo", project=project)
    from bot.features import zz_demo  # type: ignore[attr-defined]

    tg = FakeTelegram()
    app = build_app(tg, tmp_path / "data")
    app.add_handlers(list(zz_demo.feature.handlers))
    await app.initialize()
    try:
        await click(app, 42, "zz_demo.menu")
        assert tg.sent("editMessageText")[-1]["text"] == "Zz Demo"
        await click(app, 42, "zz_demo.ask")
        await send(app, 42, "two pizzas")
        assert tg.sent("sendMessage")[-1]["text"] == "You sent: <b>two pizzas</b> ✅"
    finally:
        await app.shutdown()


@pytest.mark.usefixtures("database")
async def test_generated_admin_feature_is_admin_only(project: Project, tmp_path: Path) -> None:
    create_feature("zz_admin_demo", admin=True, project=project)
    from bot.features import zz_admin_demo  # type: ignore[attr-defined]

    assert zz_admin_demo.feature.admin_menu and not zz_admin_demo.feature.user_menu
    tg = FakeTelegram()
    app = build_app(tg, tmp_path / "data")
    app.add_handlers(list(zz_admin_demo.feature.handlers))
    await app.initialize()
    try:
        await click(app, 42, "zz_admin_demo.menu")
        assert "permission" in tg.sent("answerCallbackQuery")[-1]["text"]
        await click(app, OWNER_ID, "zz_admin_demo.menu")
        assert tg.sent("editMessageText")[-1]["text"] == "Zz Admin Demo"
    finally:
        await app.shutdown()


def test_cli(
    project: Project, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import bot.__main__ as cli
    import bot.scaffold

    monkeypatch.setattr(bot.scaffold, "Project", lambda: project)
    monkeypatch.setattr(cli, "PROJECT_ROOT", project.features_dir.parent)
    cli.main(["new-feature", "zz_demo"])
    assert "Created user feature 'zz_demo' in features/zz_demo" in capsys.readouterr().out

    with pytest.raises(SystemExit) as exit_info:
        cli.main(["new-feature", "Bad-Name"])
    assert exit_info.value.code == 2
    assert "invalid name" in capsys.readouterr().err
