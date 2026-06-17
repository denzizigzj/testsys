from datetime import datetime, timezone

import httpx

from bot.config import settings


class ApiClient:
    def __init__(self) -> None:
        self._base = settings.API_BASE_URL.rstrip("/")
        self._jwt: str | None = None
        self._jwt_expires_at: datetime | None = None

    async def _ensure_token(self, client: httpx.AsyncClient) -> str:
        now = datetime.now(timezone.utc)
        if self._jwt and self._jwt_expires_at and now < self._jwt_expires_at:
            return self._jwt

        response = await client.post(
            f"{self._base}/api/v1/auth/token",
            json={
                "client_id": settings.JWT_CLIENT_ID,
                "client_secret": settings.JWT_CLIENT_SECRET,
            },
        )
        response.raise_for_status()
        data = response.json()
        self._jwt = data["access_token"]
        from datetime import timedelta

        self._jwt_expires_at = now + timedelta(minutes=55)
        return self._jwt

    async def _auth_headers(self, client: httpx.AsyncClient) -> dict[str, str]:
        token = await self._ensure_token(client)
        return {"Authorization": f"Bearer {token}"}

    async def get_profile(self, telegram_id: int, fio: str | None = None) -> dict:
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = await self._auth_headers(client)
            params = {"fio": fio} if fio else None
            response = await client.get(
                f"{self._base}/api/v1/bot/profile/{telegram_id}",
                headers=headers,
                params=params,
            )
            response.raise_for_status()
            return response.json()

    async def get_state(self, telegram_id: int) -> str:
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = await self._auth_headers(client)
            response = await client.get(
                f"{self._base}/api/v1/bot/state/{telegram_id}",
                headers=headers,
            )
            response.raise_for_status()
            return response.json()["section"]

    async def set_state(self, telegram_id: int, section: str) -> None:
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = await self._auth_headers(client)
            response = await client.put(
                f"{self._base}/api/v1/bot/state/{telegram_id}",
                headers=headers,
                json={"section": section},
            )
            response.raise_for_status()

    async def list_assigned_tests(self, telegram_id: int) -> list[dict]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = await self._auth_headers(client)
            response = await client.get(
                f"{self._base}/api/v1/bot/assignments/{telegram_id}",
                headers=headers,
            )
            response.raise_for_status()
            return response.json()

    async def list_employees(self, telegram_id: int) -> list[dict]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = await self._auth_headers(client)
            response = await client.get(
                f"{self._base}/api/v1/bot/employees/{telegram_id}",
                headers=headers,
            )
            response.raise_for_status()
            return response.json()

    async def get_report(self, telegram_id: int) -> dict:
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = await self._auth_headers(client)
            response = await client.get(
                f"{self._base}/api/v1/bot/reports/{telegram_id}",
                headers=headers,
            )
            response.raise_for_status()
            return response.json()

    async def download_export(self, telegram_id: int, fmt: str = "xlsx") -> tuple[bytes, str, str]:
        async with httpx.AsyncClient(timeout=60.0) as client:
            headers = await self._auth_headers(client)
            response = await client.get(
                f"{self._base}/api/v1/bot/export/{telegram_id}",
                headers=headers,
                params={"fmt": fmt},
            )
            response.raise_for_status()
            disposition = response.headers.get("content-disposition", "")
            filename = "export.xlsx"
            if "filename=" in disposition:
                filename = disposition.split("filename=")[-1].strip('"')
            media = response.headers.get("content-type", "application/octet-stream")
            return response.content, filename, media

    async def download_certificate(self, telegram_id: int, session_id: int) -> bytes:
        async with httpx.AsyncClient(timeout=60.0) as client:
            headers = await self._auth_headers(client)
            response = await client.get(
                f"{self._base}/api/v1/bot/sessions/{telegram_id}/{session_id}/certificate",
                headers=headers,
            )
            response.raise_for_status()
            return response.content

    async def download_protocol(self, telegram_id: int, session_id: int) -> bytes:
        async with httpx.AsyncClient(timeout=60.0) as client:
            headers = await self._auth_headers(client)
            response = await client.get(
                f"{self._base}/api/v1/bot/sessions/{telegram_id}/{session_id}/protocol",
                headers=headers,
            )
            response.raise_for_status()
            return response.content

    async def list_tests(self) -> list[dict]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = await self._auth_headers(client)
            response = await client.get(f"{self._base}/api/v1/tests", headers=headers)
            response.raise_for_status()
            return response.json()

    async def list_tests_for_assign(self) -> list[dict]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = await self._auth_headers(client)
            response = await client.get(f"{self._base}/api/v1/bot/tests", headers=headers)
            response.raise_for_status()
            return response.json()

    async def assign_test(
        self,
        manager_telegram_id: int,
        employee_telegram_id: int,
        test_id: int,
        fio: str | None = None,
    ) -> dict:
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = await self._auth_headers(client)
            payload = {
                "manager_telegram_id": manager_telegram_id,
                "employee_telegram_id": employee_telegram_id,
                "test_id": test_id,
            }
            if fio:
                payload["fio"] = fio
            response = await client.post(
                f"{self._base}/api/v1/bot/assign",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            return response.json()

    async def create_session(self, telegram_id: int, test_id: int) -> dict:
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = await self._auth_headers(client)
            response = await client.post(
                f"{self._base}/api/v1/test-sessions",
                headers=headers,
                json={"employee_telegram_id": telegram_id, "test_id": test_id},
            )
            response.raise_for_status()
            return response.json()

    async def get_session(self, session_id: int) -> dict:
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = await self._auth_headers(client)
            response = await client.get(
                f"{self._base}/api/v1/test-sessions/{session_id}",
                headers=headers,
            )
            response.raise_for_status()
            return response.json()

    async def get_session_result(self, session_id: int) -> dict:
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = await self._auth_headers(client)
            response = await client.get(
                f"{self._base}/api/v1/test-sessions/{session_id}/result",
                headers=headers,
            )
            response.raise_for_status()
            return response.json()

    async def get_employee_history(self, telegram_id: int) -> list[dict]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = await self._auth_headers(client)
            response = await client.get(
                f"{self._base}/api/v1/employees/{telegram_id}/history",
                headers=headers,
            )
            response.raise_for_status()
            return response.json()

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self._base}/health")
                return response.status_code == 200
        except httpx.HTTPError:
            return False


api_client = ApiClient()
