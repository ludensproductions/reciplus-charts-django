import subprocess
import tempfile
from pathlib import Path
from sys import executable
from time import sleep

import requests
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.graphs import consts
from apps.graphs.discord_webhook import RED_COLOR, Embed, send_message_to_webhook

MAX_RETRIES = 5  # Retries after the first attempt (6 attempts in total).
RETRY_DELAY_SECONDS = 5
REQUEST_TIMEOUT = (5, 60)


def dependency_track_configured() -> bool:
    """Tell whether every setting needed to upload the SBOM is set.

    Returns:
        bool: True when the URL, the API key and the project UUID are all set.
    """
    return all([settings.DT_API_URL_EXTERNAL, settings.DT_API_KEY, settings.DT_PROJECT_UUID])


class DependencyTrackClient:
    """Client to interact with Dependency Track."""

    def __init__(self, api_url: str, api_key: str):
        """Stores the connection settings.

        Args:
            api_url: Base URL of the Dependency Track server (without ``/api/v1``).
            api_key: API key sent in the ``X-Api-Key`` header.
        """
        self.api_url = api_url.rstrip("/")
        self.api_key = api_key
        self.session: requests.Session | None = None

    def get_session(self) -> requests.Session:
        """Returns a requests session configured with the API key."""
        if self.session is None:
            self.session = requests.Session()
            self.session.headers.update({"X-Api-Key": self.api_key})
        return self.session

    def upload_sbom(self, sbom_file_path: Path, project_uuid: str):
        """Uploads the SBOM to Dependency Track.

        Args:
            sbom_file_path: Path of the SBOM JSON file.
            project_uuid: UUID of the target Dependency Track project.

        Returns:
            The JSON body of the response.

        Raises:
            requests.RequestException: If the request fails or the response is not successful.
        """
        url = f"{self.api_url}/api/v1/bom"
        with sbom_file_path.open("rb") as sbom_file:
            response = self.get_session().post(
                url,
                files={"bom": ("sbom.json", sbom_file, "application/json")},
                data={"project": project_uuid},
                timeout=REQUEST_TIMEOUT,
            )
        response.raise_for_status()
        return response.json()


class Command(BaseCommand):
    """Checks the project dependencies for vulnerabilities using Dependency Track."""

    help = consts.DT_COMMAND_HELP

    def handle(self, *args, **opts):
        """Retries the scan; if every attempt fails, alerts Discord and fails the task.

        Raises:
            CommandError: If the scan failed in all attempts.
        """
        if not dependency_track_configured():
            self.stderr.write(self.style.WARNING(consts.DT_NOT_CONFIGURED_MESSAGE))
            return

        attempts = MAX_RETRIES + 1
        for attempt in range(1, attempts + 1):
            try:
                self.run_scan()
            except (CommandError, OSError) as e:  # OSError covers requests.RequestException
                error = e
                message = consts.DT_ATTEMPT_FAILED_MESSAGE.format(attempt=attempt, attempts=attempts, error=e)
                self.stderr.write(self.style.ERROR(message))
                if attempt < attempts:
                    sleep(RETRY_DELAY_SECONDS)
            else:
                self.stdout.write(self.style.SUCCESS(consts.DT_SCAN_SUCCESS_MESSAGE))
                return

        self.notify_failure(attempts, error)
        raise CommandError(consts.DT_SCAN_FAILED_MESSAGE.format(attempts=attempts, error=error))

    def run_scan(self) -> None:
        """Generates the SBOM and uploads it to Dependency Track.

        Dependency Track analyzes the BOM by itself once it finishes processing the upload, so no extra
        analysis request is made (it would race against the BOM processing).

        Raises:
            CommandError: If the SBOM cannot be generated or is empty.
            requests.RequestException: If Dependency Track rejects or fails a request.
        """
        with tempfile.TemporaryDirectory() as tmp:
            sbom = Path(tmp) / "sbom.json"
            command = self.build_sbom_command(sbom)
            try:
                subprocess.run(command, capture_output=True, text=True, check=True, cwd=settings.BASE_DIR)
            except subprocess.CalledProcessError as e:
                raise CommandError(consts.DT_SBOM_ERROR_MESSAGE.format(error=e.stderr)) from e
            if not sbom.exists() or sbom.stat().st_size == 0:
                raise CommandError(consts.DT_SBOM_EMPTY_MESSAGE)

            client = DependencyTrackClient(api_url=settings.DT_API_URL_EXTERNAL, api_key=settings.DT_API_KEY)
            client.upload_sbom(sbom, settings.DT_PROJECT_UUID)

    def build_sbom_command(self, sbom: Path) -> list[str]:
        """Returns the command that writes the SBOM to ``sbom``.

        uv projects (a ``uv.lock`` that locks at least one package) export the locked versions without dev
        dependencies. Any other project (requirements files, like this one) scans what is installed in the
        running environment with cyclonedx-bom, so the SBOM lists what the container really runs: the base
        image plus ``requirements.project.txt``.

        Args:
            sbom: Path where the SBOM is written.

        Returns:
            The command as an argument list.
        """
        uv_lock = Path(settings.BASE_DIR) / "uv.lock"
        if uv_lock.exists() and "[[package]]" in uv_lock.read_text(encoding="utf-8"):
            return ["uv", "export", "--format", "cyclonedx1.5", "--frozen", "--no-dev", "--output-file", str(sbom)]
        return [executable, "-m", "cyclonedx_py", "environment", "--output-file", str(sbom)]

    def notify_failure(self, attempts: int, error: Exception) -> None:
        """Alerts Discord that the scan failed in every attempt.

        Args:
            attempts: Number of attempts made.
            error: The last error raised.
        """
        url = settings.DT_DISCORD_WEBHOOK_URL
        if not url:
            self.stderr.write(self.style.WARNING(consts.DT_WEBHOOK_NOT_CONFIGURED_MESSAGE))
            return
        embed = Embed(
            title=consts.DT_ALERT_TITLE.format(project=settings.PROJECT_CODENAME).strip(),
            description=consts.DT_ALERT_DESCRIPTION.format(attempts=attempts, error=str(error)[:1500]),
            color=RED_COLOR,
        )
        try:
            send_message_to_webhook(url, embeds=[embed])
        except Exception as e:  # The alert must never hide the original error.
            self.stderr.write(self.style.ERROR(consts.DT_ALERT_SEND_ERROR_MESSAGE.format(error=e)))
