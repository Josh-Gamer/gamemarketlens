from __future__ import annotations

from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPOSITORY_ROOT = BACKEND_ROOT.parent


def _read(root: Path, relative_path: str) -> str:
    return (root / relative_path).read_text(encoding="utf-8")


def test_identity_domain_has_no_analysis_evidence_or_persistence_dependency() -> None:
    identity_source = "\n".join(
        path.read_text(encoding="utf-8")
        for path in sorted(
            (BACKEND_ROOT / "src/game_market_intel/identity").glob("*.py")
        )
    )
    for forbidden in (
        "accepted_evidence",
        "cmp-",
        "fb-",
        "run_custom_analysis",
        "AnalysisResult",
        "ProjectPersistenceService",
        "game_market_intel.storage",
        "game_market_intel.analysis",
        "game_market_intel.services.analysis",
        "openai",
    ):
        assert forbidden not in identity_source


def test_identity_ui_has_no_browser_or_project_persistence_path() -> None:
    for relative_path in (
        "frontend/src/GameMatchTechnicalPreviewWorkspace.tsx",
        "frontend/src/components/ResearchPreparation.tsx",
        "frontend/src/gameIdentity.ts",
        "frontend/src/gameIdentityMatches.ts",
        "frontend/src/gameIdentityIgdbSelection.ts",
    ):
        identity_source = _read(REPOSITORY_ROOT, relative_path)
        for forbidden in (
            "localStorage",
            "sessionStorage",
            "indexedDB",
            "window.history",
            "window.location",
            "Project Records",
            "decision brief",
            "manualIntakeDraft",
        ):
            assert forbidden not in identity_source, (relative_path, forbidden)
    for retired_path in (
        "frontend/src/GameIdentityPanel.tsx",
        "frontend/src/manualIntakeDraft.ts",
    ):
        assert not (REPOSITORY_ROOT / retired_path).exists()


def test_igdb_allowlist_excludes_content_scoring_and_media_fields() -> None:
    adapter_source = _read(BACKEND_ROOT, "src/game_market_intel/identity/igdb.py")
    field_literal = adapter_source.split("IGDB_FIELDS = (", 1)[1].split(")\n\n", 1)[0]
    for forbidden in (
        "summary",
        "storyline",
        "rating",
        "reviews",
        "screenshots",
        "artworks",
        "cover",
        "videos",
        "popularity",
        "hypes",
        "follows",
        "websites",
    ):
        assert forbidden not in field_literal
    assert field_literal.count("release_dates.status.name") == 1


def test_identity_uses_one_explicit_adapter_without_a_provider_registry() -> None:
    service_source = _read(BACKEND_ROOT, "src/game_market_intel/identity/service.py")
    adapter_source = _read(BACKEND_ROOT, "src/game_market_intel/identity/igdb.py")
    assert "class IgdbIdentityAdapter" in adapter_source
    assert "self._adapter = adapter or IgdbIdentityAdapter()" in service_source
    assert "provider_registry" not in service_source.casefold()
    assert "fallback" not in service_source.casefold()


def test_local_env_loading_is_explicit_documented_and_untracked() -> None:
    root_readme = _read(REPOSITORY_ROOT, "README.md")
    backend_readme = _read(BACKEND_ROOT, "README.md")
    demo = _read(REPOSITORY_ROOT, "docs/demo_walkthrough.md")
    app_source = _read(BACKEND_ROOT, "src/game_market_intel/api/app.py")
    gitignore = _read(REPOSITORY_ROOT, ".gitignore").splitlines()

    for documentation in (root_readme, backend_readme, demo):
        assert "--env-file .env" in documentation
        assert "does not automatically" in documentation or (
            "does not load `.env` implicitly" in documentation
        )
    assert "load_settings(env_file=None)" in app_source
    assert ".env" in gitignore
