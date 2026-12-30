import uuid
from datetime import date, datetime
from typing import Optional
from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from fastapi.responses import FileResponse

app = FastAPI(title="QueueCare API")

@app.get("/")
def serve_ui():
    return FileResponse("static/index.html")


users = []
tokens = {}
appointments = []


@app.exception_handler(RequestValidationError)
def validation_exception_handler(request, exc):
    return JSONResponse(status_code=400, content={"detail": "Invalid or missing request fields"})


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str
    role: str


class LoginRequest(BaseModel):
    email: str
    password: str


class AppointmentCreate(BaseModel):
    date: str
    reason: str
    doctor: str


class AppointmentUpdate(BaseModel):
    date: Optional[str] = None
    reason: Optional[str] = None
    doctor: Optional[str] = None


def get_current_user(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid token")
    token = authorization.split(" ")[1]
    user = tokens.get(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return user


def parse_booking_date(date_str: str) -> str:
    parsed = None
    for fmt in ("%d-%m-%Y", "%Y-%m-%d"):
        try:
            parsed = datetime.strptime(date_str, fmt).date()
            break
        except ValueError:
            continue
    if parsed is None:
        raise HTTPException(status_code=400, detail="Invalid date format. Use DD-MM-YYYY")
    if parsed < date.today():
        raise HTTPException(status_code=400, detail="Cannot book or reschedule to a past date")
    return parsed.strftime("%d-%m-%Y")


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


@app.post("/appointments", status_code=201)
def create_appointment(data: AppointmentCreate, user: dict = Depends(get_current_user)):
    if not data.reason.strip() or not data.doctor.strip():
        raise HTTPException(status_code=400, detail="Reason and doctor cannot be empty")

    normalized_date = parse_booking_date(data.date)

    for appt in appointments:
        if (
            appt["patient_id"] == user["id"]
            and appt["date"] == normalized_date
            and appt["status"] != "cancelled"
        ):
            raise HTTPException(status_code=400, detail="Duplicate booking on the same day")

    same_day_count = sum(1 for a in appointments if a["date"] == normalized_date)
    new_appt = {
        "id": len(appointments) + 1,
        "patient_id": user["id"],
        "patient_name": user["name"],
        "date": normalized_date,
        "reason": data.reason,
        "doctor": data.doctor,
        "queue_number": same_day_count + 1,
        "status": "scheduled",
    }
    appointments.append(new_appt)
    return new_appt


@app.get("/appointments")
def get_appointments(user: dict = Depends(get_current_user)):
    if user["role"] == "staff":
        return appointments
    return [a for a in appointments if a["patient_id"] == user["id"]]


@app.get("/appointments/{appt_id}")
def get_appointment(appt_id: int, user: dict = Depends(get_current_user)):
    for appt in appointments:
        if appt["id"] == appt_id:
            if user["role"] != "staff" and appt["patient_id"] != user["id"]:
                raise HTTPException(status_code=403, detail="Access denied")
            return appt
    raise HTTPException(status_code=404, detail="Appointment not found")


@app.put("/appointments/{appt_id}")
def update_appointment(appt_id: int, data: AppointmentUpdate, user: dict = Depends(get_current_user)):
    for appt in appointments:
        if appt["id"] == appt_id:
            if user["role"] != "staff" and appt["patient_id"] != user["id"]:
                raise HTTPException(status_code=403, detail="Access denied")
            if appt["status"] == "cancelled":
                raise HTTPException(status_code=400, detail="Cannot update a cancelled appointment")

            if data.date is not None:
                normalized_date = parse_booking_date(data.date)
                for other in appointments:
                    if (
                        other["id"] != appt_id
                        and other["patient_id"] == appt["patient_id"]
                        and other["date"] == normalized_date
                        and other["status"] != "cancelled"
                    ):
                        raise HTTPException(status_code=400, detail="Duplicate booking on the target date")
                appt["date"] = normalized_date

            if data.reason is not None:
                if not data.reason.strip():
                    raise HTTPException(status_code=400, detail="Reason cannot be empty")
                appt["reason"] = data.reason
            if data.doctor is not None:
                if not data.doctor.strip():
                    raise HTTPException(status_code=400, detail="Doctor cannot be empty")
                appt["doctor"] = data.doctor
            return appt
    raise HTTPException(status_code=404, detail="Appointment not found")


@app.delete("/appointments/{appt_id}")
def cancel_appointment(appt_id: int, user: dict = Depends(get_current_user)):
    for appt in appointments:
        if appt["id"] == appt_id:
            if user["role"] != "staff" and appt["patient_id"] != user["id"]:
                raise HTTPException(status_code=403, detail="Access denied")
            if appt["status"] == "cancelled":
                raise HTTPException(status_code=400, detail="Appointment is already cancelled")
            appt["status"] = "cancelled"
            return {"message": "Appointment cancelled", "appointment": appt}
    raise HTTPException(status_code=404, detail="Appointment not found")


@app.get("/queue/today")
def get_today_queue(user: dict = Depends(get_current_user)):
    today_str = date.today().strftime("%d-%m-%Y")
    todays = [a for a in appointments if a["date"] == today_str and a["status"] != "cancelled"]
    return sorted(todays, key=lambda x: x["queue_number"])


@app.patch("/appointments/{appt_id}/serve")
def serve_patient(appt_id: int, user: dict = Depends(get_current_user)):
    if user["role"] != "staff":
        raise HTTPException(status_code=403, detail="Only staff can mark patients as served")
    for appt in appointments:
        if appt["id"] == appt_id:
            if appt["status"] == "cancelled":
                raise HTTPException(status_code=400, detail="Cannot serve a cancelled appointment")
            if appt["status"] == "served":
                raise HTTPException(status_code=400, detail="Patient is already marked as served")
            appt["status"] = "served"
            return appt
    raise HTTPException(status_code=404, detail="Appointment not found")
