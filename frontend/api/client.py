"""API client for communicating with the FastAPI backend."""

import requests
from utils.config import SERVER_URL, API_PREFIX


class APIClient:
    def __init__(self, base_url=None):
        self.base_url = (base_url or SERVER_URL).rstrip("/")
        self.api_url = f"{self.base_url}{API_PREFIX}"

    # --- Enterprise ---

    def create_enterprise(self, data: dict) -> dict:
        r = requests.post(f"{self.api_url}/enterprises", json=data)
        return r.json()

    def get_enterprises(self) -> list:
        r = requests.get(f"{self.api_url}/enterprises")
        return r.json()

    def get_enterprise(self, eid: int) -> dict:
        r = requests.get(f"{self.api_url}/enterprises/{eid}")
        return r.json()

    def update_enterprise(self, eid: int, data: dict) -> dict:
        r = requests.put(f"{self.api_url}/enterprises/{eid}", json=data)
        return r.json()

    def delete_enterprise(self, eid: int) -> dict:
        r = requests.delete(f"{self.api_url}/enterprises/{eid}")
        return r.json()

    # --- Policy ---

    def upload_policy(self, file_path: str) -> dict:
        with open(file_path, "rb") as f:
            r = requests.post(
                f"{self.api_url}/policies/upload",
                files={"file": f},
            )
        return r.json()

    def get_policies(self) -> list:
        r = requests.get(f"{self.api_url}/policies")
        return r.json()

    def get_policy(self, pid: int) -> dict:
        r = requests.get(f"{self.api_url}/policies/{pid}")
        return r.json()

    def confirm_policy_parse(self, pid: int, data: dict) -> dict:
        r = requests.put(f"{self.api_url}/policies/{pid}/confirm", json=data)
        return r.json()

    def delete_policy(self, pid: int) -> dict:
        r = requests.delete(f"{self.api_url}/policies/{pid}")
        return r.json()

    # --- Matching ---

    def start_match(self, enterprise_id: int, policy_id: int) -> dict:
        r = requests.post(
            f"{self.api_url}/match",
            json={"enterprise_id": enterprise_id, "policy_id": policy_id},
        )
        return r.json()

    def get_match_result(self, match_id: int) -> dict:
        r = requests.get(f"{self.api_url}/match/{match_id}")
        return r.json()

    def get_match_history(self) -> list:
        r = requests.get(f"{self.api_url}/match/history")
        return r.json()

    # --- Document ---

    def generate_document(self, match_id: int) -> dict:
        r = requests.post(
            f"{self.api_url}/documents/generate",
            json={"match_id": match_id},
        )
        return r.json()

    def download_document(self, doc_id: int, save_path: str):
        r = requests.get(
            f"{self.api_url}/documents/{doc_id}/download",
            stream=True,
        )
        with open(save_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=8192):
                f.write(chunk)
        return save_path

    # --- Timeline ---

    def get_timeline(self) -> list:
        r = requests.get(f"{self.api_url}/timeline")
        return r.json()

    def update_reminder_settings(self, data: dict) -> dict:
        r = requests.put(f"{self.api_url}/settings/reminders", json=data)
        return r.json()

    def get_reminder_settings(self) -> dict:
        r = requests.get(f"{self.api_url}/settings/reminders")
        return r.json()

    # --- Dashboard ---

    def get_dashboard(self) -> dict:
        r = requests.get(f"{self.api_url}/dashboard")
        return r.json()

    # --- Health ---

    def health_check(self) -> bool:
        try:
            r = requests.get(f"{self.base_url}/health", timeout=3)
            return r.status_code == 200
        except Exception:
            return False


# Global instance
api = APIClient()
