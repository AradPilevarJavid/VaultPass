import csv

from vaultpass.online_passwords import import_csv, parse_csv


class FakeVault:
    def __init__(self, records=None):
        self.records = records or {}

    def load_credentials(self):
        return dict(self.records)

    def save_password(self, service, password, username=""):
        key = service
        if key in self.records:
            key = f"{service} ({username or 'no username'})"
        self.records[key] = {
            "service": service,
            "username": username,
            "password": password,
        }


def test_parse_chrome_csv(tmp_path):
    path = tmp_path / "chrome.csv"
    path.write_text("name,url,username,password\nGitHub,https://github.com,ada,secret\n")
    rows = parse_csv(str(path), "chrome")
    assert rows == [
        {
            "service": "GitHub",
            "url": "https://github.com",
            "username": "ada",
            "password": "secret",
            "browser": "chrome",
        }
    ]


def test_import_reports_duplicates_and_invalid_rows(tmp_path):
    path = tmp_path / "firefox.csv"
    path.write_text(
        "url,username,password\n"
        "https://example.com,ada,secret\n"
        "https://example.com,ada,secret\n"
        "https://empty.example,none,\n"
    )
    vault = FakeVault()
    result = import_csv(vault, str(path), "firefox")
    assert result.imported == 1
    assert result.duplicates == 1
    assert result.invalid == 1
