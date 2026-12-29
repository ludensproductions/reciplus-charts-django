"""check_vulnerabilities: skips without settings, uploads the SBOM and alerts Discord when it fails."""

from pathlib import Path
from unittest.mock import patch

import pytest
import requests
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.graphs.management.commands import check_vulnerabilities as command_module


@pytest.fixture
def dt(settings):
    """Fill the Dependency Track settings with fake values."""
    settings.DT_API_URL_EXTERNAL = "http://dt.invalid"
    settings.DT_API_KEY = "fake"
    settings.DT_PROJECT_UUID = "uuid"
    settings.DT_DISCORD_WEBHOOK_URL = "http://discord.invalid/hook"
    return settings


def fake_cyclonedx(command, **_):
    """Write an SBOM where the command asks for it."""
    Path(command[-1]).write_text("{}", encoding="utf-8")


def test_without_settings_nothing_is_sent(dt):
    """A server without DT_* variables must boot quietly."""
    dt.DT_API_KEY = ""
    with patch.object(command_module.subprocess, "run") as run:
        call_command("check_vulnerabilities")
    run.assert_not_called()


def test_uploads_the_sbom(dt):
    """The SBOM goes to the configured project."""
    with (
        patch.object(command_module.subprocess, "run", side_effect=fake_cyclonedx),
        patch.object(requests.Session, "post") as post,
    ):
        call_command("check_vulnerabilities")
    assert post.call_args.args[0] == "http://dt.invalid/api/v1/bom"
    assert post.call_args.kwargs["data"] == {"project": "uuid"}


def test_alerts_discord_when_every_attempt_fails(dt):
    """After all retries the command alerts and fails."""
    with (
        patch.object(command_module.subprocess, "run", side_effect=fake_cyclonedx),
        patch.object(requests.Session, "post", side_effect=requests.ConnectionError("down")),
        patch.object(command_module, "sleep"),
        patch.object(command_module, "send_message_to_webhook") as webhook,
        pytest.raises(CommandError),
    ):
        call_command("check_vulnerabilities")
    webhook.assert_called_once()
