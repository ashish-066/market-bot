import json
from pathlib import Path

from app.config import FIXTURES_DIR


class ClientAccessError(PermissionError):
    pass


class DataSource:

    DATA_FILES = {
        "metadata": "meta.json",
        "campaigns": "ads_campaign_daily.json",
        "keywords": "ads_keyword_daily.json",
        "change_history": "ads_change_history.json",
        "ga4_source_medium": "ga4_source_medium.json",
        "ga4_landing_pages": "ga4_landing_page.json"
    }

    def __init__(
        self,
        authorized_client_id: str,
        fixtures_dir: Path = FIXTURES_DIR
    ):
        self._client_id = authorized_client_id
        self._fixtures_dir = Path(fixtures_dir).resolve()

        if not self._fixtures_dir.is_dir():
            raise FileNotFoundError(
                "Fixtures directory does not exist."
            )

        self._get_client_directory(authorized_client_id)

    @property
    def client_id(self):
        return self._client_id

    def _validate_client_access(self, requested_client_id):

        if requested_client_id != self._client_id:
            raise ClientAccessError(
                "Access denied: cross-client request."
            )

    def _get_client_directory(self, client_id):

        self._validate_client_access(client_id)

        # Reject invalid client identifiers.
        if (
            not client_id
            or client_id in (".", "..")
            or "/" in client_id
            or "\\" in client_id
        ):
            raise ClientAccessError(
                "Invalid client identifier."
            )

        client_directory = self._fixtures_dir / client_id

        # Reject symbolic links to other locations.
        if client_directory.is_symlink():
            raise ClientAccessError(
                "Symbolic client directories are not allowed."
            )

        client_directory = client_directory.resolve()

        if client_directory.parent != self._fixtures_dir:
            raise ClientAccessError(
                "Invalid client directory."
            )

        if not client_directory.is_dir():
            raise FileNotFoundError(
                "Authorized client directory does not exist."
            )

        return client_directory

    def _load_json(self, dataset, client_id=None):

        if client_id is None:
            client_id = self._client_id

        client_directory = self._get_client_directory(
            client_id
        )

        if dataset not in self.DATA_FILES:
            raise ValueError("Unknown dataset.")

        filename = self.DATA_FILES[dataset]

        file_path = client_directory / filename

        if file_path.is_symlink():
            raise ClientAccessError(
                "Symbolic data files are not allowed."
            )

        file_path = file_path.resolve()

        if file_path.parent != client_directory:
            raise ClientAccessError(
                "Invalid data file path."
            )

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Required dataset not found: {filename}"
            )

        with file_path.open("r", encoding="utf-8") as file:
            return json.load(file)

    def _load_rows(self, dataset, client_id=None):

        data = self._load_json(dataset, client_id)

        if isinstance(data, list):
            rows = data

        elif isinstance(data, dict):

            candidates = [
                value for value in data.values()
                if isinstance(value, list)
            ]

            if len(candidates) != 1:
                raise ValueError(
                    f"Ambiguous dataset structure: {dataset}"
                )

            rows = candidates[0]

        else:
            raise ValueError(
                f"Invalid dataset structure: {dataset}"
            )

        if not all(isinstance(row, dict) for row in rows):
            raise ValueError(
                f"Invalid records in dataset: {dataset}"
            )

        return rows

    def get_client_metadata(self, client_id=None):

        data = self._load_json("metadata", client_id)

        if not isinstance(data, dict):
            raise ValueError("Invalid metadata structure.")

        return data

    def get_campaign_data(self, client_id=None):

        return self._load_rows(
            "campaigns", client_id
        )

    def get_keyword_data(self, client_id=None):

        return self._load_rows(
            "keywords", client_id
        )

    def get_change_history(self, client_id=None):

        return self._load_rows(
            "change_history", client_id
        )

    def get_ga4_source_medium(self, client_id=None):

        return self._load_rows(
            "ga4_source_medium", client_id
        )

    def get_ga4_landing_pages(self, client_id=None):

        return self._load_rows(
            "ga4_landing_pages", client_id
        )
