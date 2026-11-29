import pytest


@pytest.fixture(scope="session")
def django_db_setup():
    """Charts has no migrations for the shared models (they live in reciplus-common's migrator),
    so pytest-django cannot build a throwaway test DB. Use the real dev DB instead; every test
    runs inside pytest-django's transaction and is rolled back — same approach as
    reciplus-djangoninja/tests/conftest.py."""
