from pydantic import BaseModel,Field

class UserRegister(BaseModel):
    username :str = Field(min_length=3,max_length=20)
    password:str = Field(min_length=8)

class UserLogin(BaseModel):
    username :str = Field(min_length=3,max_length=20)
    password:str 
    
class TokenResponse(BaseModel):
    access_token : str
    token_type : str