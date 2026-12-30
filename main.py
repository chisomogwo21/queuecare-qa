import uuid
from typing import Optional
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel

app = FastAPI(title="QueueCare API")

users = []
tokens = {}


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str
    role: str


class LoginRequest(BaseModel):
    email: str
    password: str


def get_current_user(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid token")
    token = authorization.split(" ")[1]
    user = tokens.get(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return user


@app.post("/register", status_code=201)
def register(data: RegisterRequest):
    if data.role not in ["patient", "staff"]:
        raise HTTPException(status_code=400, detail="Role must be 'patient' or 'staff'")

    for u in users:
        if u["email"] == data.email:
            raise HTTPException(status_code=400, detail="Email already registered")

    new_user = {
        "id": len(users) + 1,
        "name": data.name,
        "email": data.email,
        "password": data.password,
        "role": data.role,
    }
    users.append(new_user)
    return {"message": "User registered successfully", "user_id": new_user["id"]}


@app.post("/login")
def login(data: LoginRequest):
    for u in users:
        if u["email"] == data.email and u["password"] == data.password:
            token = str(uuid.uuid4())
            tokens[token] = u
            return {
                "access_token": token,
                "token_type": "bearer",
                "role": u["role"],
                "name": u["name"],
            }
    raise HTTPException(status_code=401, detail="Invalid email or password")
