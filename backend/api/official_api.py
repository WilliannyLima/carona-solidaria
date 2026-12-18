import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class OfficialApiError(Exception):
    def __init__(self, status=0, data=None):
        super().__init__("Falha na comunicação com a API oficial.")
        self.status = status
        self.data = data or {"detail": "API oficial indisponível."}


class OfficialApiClient:
    def __init__(self):
        self.base_url = os.getenv("OFFICIAL_API_URL", "http://localhost:8000/api").rstrip("/")

    def request(self, path, method="GET", data=None, token=None, timeout=5):
        url = f"{self.base_url}/{path.lstrip('/')}"
        headers = {"Accept": "application/json"}
        payload = None
        if data is not None:
            headers["Content-Type"] = "application/json"
            payload = json.dumps(data).encode("utf-8")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = Request(url, data=payload, headers=headers, method=method)
        try:
            with urlopen(request, timeout=timeout) as response:
                raw = response.read()
                return json.loads(raw.decode("utf-8")) if raw else None
        except HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            try:
                payload_error = json.loads(raw)
            except json.JSONDecodeError:
                payload_error = {"detail": "A API oficial retornou uma resposta inválida."}
            raise OfficialApiError(exc.code, payload_error)
        except (URLError, TimeoutError, OSError):
            raise OfficialApiError()

    def status(self):
        try:
            self.request("schema/")
            return {"available": True, "url": self.base_url}
        except OfficialApiError as exc:
            return {"available": False, "url": self.base_url, "status": exc.status}
