"""Tests for brew_panda.parsers."""

from brew_panda.parsers import UpgradeResult, parse_cleanup_output, parse_doctor, parse_outdated_json, parse_update_output, parse_upgrade_output


class TestParseOutdatedJson:
    def test_parses_formula_description(self):
        json_input = """{
            "formulae": [
                {"name": "git", "installed_versions": ["2.40.0"], "current_version": "2.47.0", "desc": "distributed version control system"}
            ],
            "casks": []
        }"""
        result = parse_outdated_json(json_input)
        assert len(result) == 1
        assert result[0].name == "git"
        assert result[0].description == "distributed version control system"
        assert result[0].package_type == "formula"

    def test_parses_formulae(self):
        json_input = """{
            "formulae": [
                {"name": "git", "installed_versions": ["2.40.0"], "current_version": "2.47.0"},
                {"name": "curl", "installed_versions": ["8.0.0"], "current_version": "8.5.0"}
            ],
            "casks": []
        }"""
        result = parse_outdated_json(json_input)
        assert len(result) == 2
        assert result[0].name == "git"
        assert result[0].installed_version == "2.40.0"
        assert result[0].latest_version == "2.47.0"
        assert result[0].package_type == "formula"
        assert result[0].description == ""
        assert result[1].name == "curl"

    def test_parses_casks(self):
        json_input = """{
            "formulae": [],
            "casks": [
                {"name": "firefox", "installed_versions": ["120.0"], "current_version": "121.0"}
            ]
        }"""
        result = parse_outdated_json(json_input)
        assert len(result) == 1
        assert result[0].name == "firefox"
        assert result[0].package_type == "cask"
        assert result[0].description == ""

    def test_parses_mixed_formulae_and_casks(self):
        json_input = """{
            "formulae": [{"name": "python", "installed_versions": ["3.12"], "current_version": "3.13"}],
            "casks": [{"name": "vscode", "installed_versions": ["1.90"], "current_version": ["1.91"]}]
        }"""
        result = parse_outdated_json(json_input)
        assert len(result) == 2

    def test_skips_missing_required_keys(self):
        json_input = """{
            "formulae": [
                {"name": "git"},
                {"installed_versions": ["1.0"], "current_version": "2.0"}
            ]
        }"""
        result = parse_outdated_json(json_input)
        assert result == []

    def test_skips_empty_installed_versions(self):
        json_input = """{
            "formulae": [
                {"name": "git", "installed_versions": [], "current_version": "2.47.0"}
            ]
        }"""
        result = parse_outdated_json(json_input)
        assert result == []

    def test_handles_none_installed_versions(self):
        json_input = """{
            "formulae": [
                {"name": "git", "installed_versions": null, "current_version": "2.47.0"}
            ]
        }"""
        result = parse_outdated_json(json_input)
        assert result == []

    def test_handles_invalid_json(self):
        result = parse_outdated_json("not json at all")
        assert result == []

    def test_handles_empty_output(self):
        result = parse_outdated_json("{}")
        assert result == []

    def test_parses_pinned_flag(self):
        json_input = """{
            "formulae": [
                {"name": "git", "installed_versions": ["1.0"], "current_version": "2.0", "pinned": true}
            ],
            "casks": []
        }"""
        result = parse_outdated_json(json_input)
        assert result[0].pinned is True

    def test_defaults_pinned_false(self):
        json_input = """{
            "formulae": [
                {"name": "git", "installed_versions": ["1.0"], "current_version": "2.0"}
            ],
            "casks": []
        }"""
        result = parse_outdated_json(json_input)
        assert result[0].pinned is False


class TestParseDoctor:
    def test_parses_error(self):
        raw = """Error: The following directories are not owned by the user.
  /usr/local/share

Some other text."""
        result = parse_doctor(raw)
        assert len(result) == 1
        assert result[0].severity == "error"
        assert "/usr/local/share" in result[0].message

    def test_parses_warning(self):
        raw = """Warning: You have linked to a non-standard path
  /opt/homebrew is not in your PATH"""
        result = parse_doctor(raw)
        assert len(result) == 1
        assert result[0].severity == "warning"

    def test_parses_note(self):
        raw = """Note: This is just a note.
  Nothing serious here."""
        result = parse_doctor(raw)
        assert len(result) == 1
        assert result[0].severity == "note"

    def test_parses_homemake_homebrew_doctor_note(self):
        raw = """HOMEBREW_DOCTOR_NOTE: Custom note.
  Details here."""
        result = parse_doctor(raw)
        assert len(result) == 1
        assert result[0].severity == "note"

    def test_parses_multiple_warnings(self):
        raw = """Error: First error message.
  Detail line.
Warning: Second warning.
Note: Third note."""
        result = parse_doctor(raw)
        assert len(result) == 3
        assert [r.severity for r in result] == ["error", "warning", "note"]

    def test_handles_empty_output(self):
        result = parse_doctor("")
        assert result == []

    def test_handles_no_severity_prefixes(self):
        raw = """Just some random text.
  Indented but no severity prefix."""
        result = parse_doctor(raw)
        assert result == []

    def test_preserves_multiline_message(self):
        raw = """Error: Multiple lines here.
  Line two.
  Line three."""
        result = parse_doctor(raw)
        assert "Line two" in result[0].message
        assert "Line three" in result[0].message


class TestParseUpgradeOutput:
    def test_returns_upgrade_result(self):
        result = parse_upgrade_output("")
        assert isinstance(result, UpgradeResult)

    def test_already_up_to_date(self):
        result = parse_upgrade_output("Already up to date.")
        assert result.summary == "Already up to date"

    def test_with_counts(self):
        raw = """==> Auto-updated Homebrew!
Updated 2 taps.
==> Upgrading 3 outdated packages:
git 2.40.0 -> 2.47.0
curl 8.0.0 -> 8.5.0
python@3.12 3.12.0 -> 3.12.4

Upgrade complete. 3 upgraded, 1 reinstalled, 2 uninstalled, 0 newly installed."""
        result = parse_upgrade_output(raw)
        assert "upgraded" in result.summary
        assert "reinstalled" in result.summary

    def test_empty_output(self):
        result = parse_upgrade_output("")
        assert result.summary == "upgrade completed"

    def test_unparseable_output(self):
        result = parse_upgrade_output("some random text")
        assert result.summary == "upgrade completed"

    def test_parses_failed_packages(self):
        raw = """==> Upgrading git
Error: git not upgraded because it has unmet dependencies.
Error: curl not upgraded because it is pinned."""
        result = parse_upgrade_output(raw)
        assert "git" in result.failed
        assert "curl" in result.failed

    def test_parses_upgraded_names(self):
        raw = """==> Upgrading git
==> Upgrading curl
==> Upgrading openssl"""
        result = parse_upgrade_output(raw)
        assert "git" in result.upgraded_names
        assert "curl" in result.upgraded_names
        assert "openssl" in result.upgraded_names

    def test_no_failures_returns_empty_list(self):
        result = parse_upgrade_output("Upgrade complete. 1 upgraded.")
        assert result.failed == []

    def test_no_upgraded_names_returns_empty_list(self):
        result = parse_upgrade_output("Already up to date.")
        assert result.upgraded_names == []


class TestParseCleanupOutput:
    def test_with_freed_space(self):
        raw = """Removing: /usr/local/Cellar/python@3.11/3.11.6... (2,456 files, 52.3MB)

Removed 3 versions, freed 8.5GB of disk space."""
        result = parse_cleanup_output(raw)
        assert "freed" in result
        assert "8.5GB" in result
        assert "3 versions" in result

    def test_removing_lines_only(self):
        raw = """Removing: /usr/local/Cellar/foo/1.0... (1 file, 1MB)
Removing: /usr/local/Cellar/bar/2.0... (2 files, 5MB)"""
        result = parse_cleanup_output(raw)
        assert "removed" in result
        assert "2 cached" in result

    def test_empty_output(self):
        result = parse_cleanup_output("")
        assert result == "cleanup completed"


class TestParseUpdateOutput:
    def test_already_up_to_date(self):
        result = parse_update_output("Already up to date.")
        assert result == "Already up to date"

    def test_with_taps_updated(self):
        raw = """Updated Homebrew from abc1234 to def5678.
Updated 2 taps.
==> Updated Formulae
git curl"""
        result = parse_update_output(raw)
        assert "updated" in result
        assert "2 taps" in result

    def test_empty_output(self):
        result = parse_update_output("")
        assert result == "update completed"
