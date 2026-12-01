from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from auth.schemas import UserRegister, UserLogin, TokenResponse
from models import User
from database import get_db
from auth.utils import hash_password, verify_password
from auth.jwt_utils import create_token

router = APIRouter()


@router.post("/auth/register", status_code=201)
def register(user: UserRegister, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.username == user.username).first()

    if existing_user:
        raise HTTPException(status_code=409, detail="USERNAME ALREADY EXIST")

    hashed_password = hash_password(user.password)
    new_user = User(username=user.username, hashed_password=hashed_password)
    db.add(new_user)
    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        # specific exception handling
        if e.orig.diag.constraint_name == "users_username_key":
            raise HTTPException(status_code=409, detail="Username already exists")

    db.refresh(new_user)

    return {
        "id": new_user.id,
        "username": new_user.username,
        "message": "Successfully registered",
    }


@router.post("/auth/login", status_code=200, response_model=TokenResponse)
def login(user: UserLogin, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.username == user.username).first()
    if not existing_user:
        raise HTTPException(status_code=401, detail="Invalid username or password")

    is_password_valid = verify_password(user.password, existing_user.hashed_password)
    if not is_password_valid:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = create_token(user_id=existing_user.id)

    return {"access_token": token, "token_type": "bearer"}
