from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.security import create_access_token, verify_client_credentials
from app.schemas.auth import TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])


class TokenRequest(BaseModel):
    client_id: str
    client_secret: str


@router.post("/token", response_model=TokenResponse)
def obtain_token(body: TokenRequest) -> TokenResponse:
    if not verify_client_credentials(body.client_id, body.client_secret):
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid client credentials",
        )
    return TokenResponse(access_token=create_access_token())
