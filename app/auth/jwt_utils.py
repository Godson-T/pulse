import os
import jwt
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv

load_dotenv()

jwt_secret_key = os.getenv("JWT_SECRET")
algorithm = os.getenv("ALGORITHM")
expiry_time = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES"))
# fail-fast validation
if expiry_time <= 0:
    raise ValueError("Token expiration must be a positive integer")


def create_token(user_id: int) -> str:
    current = datetime.now(timezone.utc)
    expiration_time = current + timedelta(minutes=expiry_time)
    token = jwt.encode(
        {"sub": str(user_id), "exp": expiration_time},
        jwt_secret_key,
        algorithm=algorithm,
    )
    return token


def decode_token(token: str) -> dict:

    return jwt.decode(
        token,
        key=jwt_secret_key,
        algorithms=[algorithm],
        options={"require": ["sub", "exp"]},
    )
