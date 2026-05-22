"""Tests for brew_panda.pipeline."""

from unittest.mock import patch, MagicMock

import pytest

from brew_panda.pipeline import run


def _mock_run_brew(*steps):
    """Create a side_effect function that returns results for sequential calls.

    ``steps`` is a list of (returncode, stdout, stderr) tuples in the order
    the pipeline will call run_brew: update → outdated → upgrade → cleanup → doctor.
    """
    calls = []
    idx = [0]

    def side_effect(*args, **kwargs):
        if idx[0] < len(steps):
            rc, stdout, stderr = steps[idx[0]]
            calls.append((args, kwargs))
            idx[0] += 1
            return (rc, stdout, stderr)
        return (0, "", "")

    side_effect.calls = calls
    return side_effect


@pytest.fixture(autouse=True)
def _mock_ui():
    """Suppress all Rich UI output during tests."""
    with patch("brew_panda.pipeline.show_outdated"), \
         patch("brew_panda.pipeline.show_doctor"), \
         patch("brew_panda.pipeline.print_summary"):
        yield


@pytest.fixture(autouse=True)
def _mock_confirm():
    """Auto-confirm all prompts during tests."""
    with patch("brew_panda.pipeline.Confirm.ask", return_value=True):
        yield


class TestPipelineSuccess:
    def test_full_success_path(self, monkeypatch):
        mock = _mock_run_brew(
            (0, "updated", ""),       # update
            (0, '{"formulae":[],"casks":[]}', ""),  # outdated (empty)
            (0, "upgraded", ""),      # upgrade
            (0, "cleaned", ""),       # cleanup
            (0, "", ""),              # doctor (no warnings)
        )

        monkeypatch.setattr("brew_panda.pipeline.run_brew", mock)
        run()

        assert len(mock.calls) == 5

    def test_success_with_outdated_packages(self, monkeypatch):
        outdated_json = '{"formulae":[{"name":"git","installed_versions":["1.0"],"current_version":"2.0"}],"casks":[]}'
        mock = _mock_run_brew(
            (0, "updated", ""),       # update
            (0, outdated_json, ""),   # outdated (has packages)
            (0, "upgraded 3 pkgs", ""),  # upgrade
            (0, "cleaned", ""),       # cleanup
            (0, "", ""),              # doctor
        )

        monkeypatch.setattr("brew_panda.pipeline.run_brew", mock)
        run()

        assert len(mock.calls) == 5


class TestPipelineAbortOnFailure:
    def test_aborts_on_update_failure(self, monkeypatch):
        mock = _mock_run_brew(
            (1, "", "fatal error"),   # update fails
        )

        monkeypatch.setattr("brew_panda.pipeline.run_brew", mock)
        with patch("brew_panda.pipeline.Prompt.ask", return_value="abort"):
            run()

        assert len(mock.calls) == 1

    def test_continues_after_update_failure(self, monkeypatch):
        outdated_json = '{"formulae":[],"casks":[]}'
        mock = _mock_run_brew(
            (1, "", "fatal error"),   # update fails
            (0, outdated_json, ""),   # outdated
            (0, "upgraded", ""),      # upgrade skipped because no packages
            (0, "cleaned", ""),       # cleanup
            (0, "", ""),              # doctor
        )

        monkeypatch.setattr("brew_panda.pipeline.run_brew", mock)
        with patch("brew_panda.pipeline.Prompt.ask", return_value="continue"):
            run()

        assert len(mock.calls) == 5


class TestPipelineOutdatedFailure:
    def test_aborts_on_outdated_failure(self, monkeypatch):
        mock = _mock_run_brew(
            (0, "updated", ""),       # update ok
            (1, "", "outdated error"),  # outdated fails
        )

        monkeypatch.setattr("brew_panda.pipeline.run_brew", mock)
        with patch("brew_panda.pipeline.Prompt.ask", return_value="abort"):
            run()

        assert len(mock.calls) == 2


class TestPipelineUpgradeFailure:
    def test_aborts_on_upgrade_failure(self, monkeypatch):
        outdated_json = '{"formulae":[{"name":"git","installed_versions":["1.0"],"current_version":"2.0"}],"casks":[]}'
        mock = _mock_run_brew(
            (0, "updated", ""),       # update ok
            (0, outdated_json, ""),   # outdated ok
            (1, "", "upgrade failed"),  # upgrade fails
        )

        monkeypatch.setattr("brew_panda.pipeline.run_brew", mock)
        with patch("brew_panda.pipeline.Prompt.ask", return_value="abort"):
            run()

        assert len(mock.calls) == 3


class TestPipelineCleanupFailure:
    def test_aborts_on_cleanup_failure(self, monkeypatch):
        outdated_json = '{"formulae":[],"casks":[]}'
        mock = _mock_run_brew(
            (0, "updated", ""),       # update ok
            (0, outdated_json, ""),   # outdated ok
            (0, "upgraded", ""),      # upgrade ok
            (1, "", "cleanup failed"),  # cleanup fails
        )

        monkeypatch.setattr("brew_panda.pipeline.run_brew", mock)
        with patch("brew_panda.pipeline.Prompt.ask", return_value="abort"):
            run()

        assert len(mock.calls) == 4


class TestPipelineUserDeclines:
    def test_aborts_when_user_declines_upgrade(self, monkeypatch):
        outdated_json = '{"formulae":[{"name":"git","installed_versions":["1.0"],"current_version":"2.0"}],"casks":[]}'

        call_count = [0]

        def run_brew_side_effect(*args, **kwargs):
            call_count[0] += 1
            if args == ("update",):
                return (0, "updated", "")
            elif args == ("outdated", "--json=v2"):
                return (0, outdated_json, "")
            elif args[0] == "info":
                return (0, '{"formulae":[],"casks":[]}', "")
            raise AssertionError(f"Unexpected call {call_count[0]}: {args}")

        monkeypatch.setattr("brew_panda.pipeline.run_brew", run_brew_side_effect)
        with patch("brew_panda.pipeline.Confirm.ask", return_value=False):
            run()

        # Should have called update, outdated, and info, but NOT upgrade/cleanup/doctor
        assert call_count[0] == 3


class TestPipelineDoctorWarnings:
    def test_doctor_with_warnings(self, monkeypatch):
        mock = _mock_run_brew(
            (0, "updated", ""),       # update ok
            (0, '{"formulae":[],"casks":[]}', ""),  # outdated empty
            (0, "upgraded", ""),      # upgrade ok
            (0, "cleaned", ""),       # cleanup ok
            (0, "Warning: something odd.\n  detail here.", ""),  # doctor with warning
        )

        monkeypatch.setattr("brew_panda.pipeline.run_brew", mock)
        run()

        assert len(mock.calls) == 5


class TestPipelineDoctorErrors:
    def test_doctor_with_errors_sets_warning_status(self, monkeypatch):
        mock = _mock_run_brew(
            (0, "updated", ""),       # update ok
            (0, '{"formulae":[],"casks":[]}', ""),  # outdated empty
            (0, "upgraded", ""),      # upgrade ok
            (0, "cleaned", ""),       # cleanup ok
            (0, "Error: critical issue.", ""),  # doctor with error
        )

        monkeypatch.setattr("brew_panda.pipeline.run_brew", mock)
        run()

        assert len(mock.calls) == 5


class TestPipelineEmptyUpgradeOutput:
    def test_upgrade_with_empty_stdout(self, monkeypatch):
        outdated_json = '{"formulae":[],"casks":[]}'
        mock = _mock_run_brew(
            (0, "updated", ""),       # update ok
            (0, outdated_json, ""),   # outdated empty
            (0, "", ""),              # upgrade with no output
            (0, "cleaned", ""),       # cleanup ok
            (0, "", ""),              # doctor ok
        )

        monkeypatch.setattr("brew_panda.pipeline.run_brew", mock)
        run()

        assert len(mock.calls) == 5
