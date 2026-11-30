from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from schemas import Userlogin,UserRegister
from models import User
from database import get_db
from utils import hash_password

router=APIRouter()

@router.post('/auth/register', status_code=201)
def register(user:UserRegister,db:Session=Depends(get_db)):
    #models.py(database-username)=userinput(schemas)
    existing_user=db.query(User).filter(User.username==user.username).first()
    
    if existing_user:
        raise HTTPException(status_code=409, detail="USERNAME ALREADY EXIST")
   
    hashed_password=hash_password(user.password)
    new_user=User(username=user.username,hashed_password=hashed_password)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {
        "id":new_user.id,
        "username":new_user.username,
        "message":"Sucessfully registered"
        
    }