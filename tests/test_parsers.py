"""Tests for brew_panda.parsers."""

from brew_panda.parsers import parse_doctor, parse_outdated_json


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
