from datetime import date, timedelta
import pytest
from fastapi.testclient import TestClient
from main import app, users, tokens, appointments

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_state():
    users.clear()
    tokens.clear()
    appointments.clear()


def register_and_login(name: str, email: str, password: str, role: str) -> str:
    client.post("/register", json={
        "name": name,
        "email": email,
        "password": password,
        "role": role,
    })
    res = client.post("/login", json={"email": email, "password": password})
    return res.json()["access_token"]


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def future_date(days: int = 1) -> str:
    return (date.today() + timedelta(days=days)).strftime("%d-%m-%Y")


def past_date(days: int = 1) -> str:
    return (date.today() - timedelta(days=days)).strftime("%d-%m-%Y")


def test_happy_register_and_login():
    reg = client.post("/register", json={
        "name": "Alice Patient",
        "email": "alice@example.com",
        "password": "Password123",
        "role": "patient",
    })
    assert reg.status_code == 201

    login = client.post("/login", json={
        "email": "alice@example.com",
        "password": "Password123",
    })
    assert login.status_code == 200
    assert "access_token" in login.json()


def test_happy_create_appointment_assigns_queue_number():
    token = register_and_login("Alice", "alice@example.com", "pass123", "patient")
    res = client.post(
        "/appointments",
        json={"date": future_date(1), "reason": "Dental Checkup", "doctor": "Dr. Kayitesi"},
        headers=auth_header(token),
    )
    assert res.status_code == 201
    data = res.json()
    assert data["queue_number"] == 1
    assert data["status"] == "scheduled"


def test_happy_fetch_all_appointments_role_filtering():
    alice_token = register_and_login("Alice", "alice@example.com", "pass123", "patient")
    bob_token = register_and_login("Bob", "bob@example.com", "pass123", "patient")
    staff_token = register_and_login("Nurse Sarah", "sarah@example.com", "pass123", "staff")

    client.post(
        "/appointments",
        json={"date": future_date(1), "reason": "Eye Exam", "doctor": "Dr. Mugisha"},
        headers=auth_header(alice_token),
    )
    client.post(
        "/appointments",
        json={"date": future_date(1), "reason": "General Consult", "doctor": "Dr. Mugisha"},
        headers=auth_header(bob_token),
    )

    alice_list = client.get("/appointments", headers=auth_header(alice_token)).json()
    staff_list = client.get("/appointments", headers=auth_header(staff_token)).json()

    assert len(alice_list) == 1
    assert alice_list[0]["patient_name"] == "Alice"
    assert len(staff_list) == 2


def test_happy_fetch_single_appointment_by_id():
    token = register_and_login("Alice", "alice@example.com", "pass123", "patient")
    created = client.post(
        "/appointments",
        json={"date": future_date(2), "reason": "Lab Test", "doctor": "Dr. Niyonzima"},
        headers=auth_header(token),
    ).json()

    res = client.get(f"/appointments/{created['id']}", headers=auth_header(token))
    assert res.status_code == 200
    assert res.json()["reason"] == "Lab Test"


def test_happy_staff_marks_patient_as_served():
    patient_token = register_and_login("Alice", "alice@example.com", "pass123", "patient")
    staff_token = register_and_login("Staff", "staff@example.com", "pass123", "staff")

    created = client.post(
        "/appointments",
        json={"date": future_date(1), "reason": "Consultation", "doctor": "Dr. Habimana"},
        headers=auth_header(patient_token),
    ).json()

    res = client.patch(f"/appointments/{created['id']}/serve", headers=auth_header(staff_token))
    assert res.status_code == 200
    assert res.json()["status"] == "served"


def test_negative_login_wrong_password():
    client.post("/register", json={
        "name": "Alice",
        "email": "alice@example.com",
        "password": "CorrectPassword",
        "role": "patient",
    })
    res = client.post("/login", json={
        "email": "alice@example.com",
        "password": "WrongPassword",
    })
    assert res.status_code == 401


def test_negative_login_non_existent_email():
    res = client.post("/login", json={
        "email": "nobody@example.com",
        "password": "Password123",
    })
    assert res.status_code == 401


def test_negative_create_appointment_missing_fields():
    token = register_and_login("Alice", "alice@example.com", "pass123", "patient")
    res = client.post(
        "/appointments",
        json={"date": future_date(1)},
        headers=auth_header(token),
    )
    assert res.status_code == 400


def test_negative_access_protected_endpoint_no_token():
    res = client.get("/appointments")
    assert res.status_code == 401


def test_negative_access_protected_endpoint_invalid_token():
    res = client.get("/appointments", headers=auth_header("fake-invalid-token"))
    assert res.status_code == 401


def test_negative_patient_accesses_another_patient_appointment():
    alice_token = register_and_login("Alice", "alice@example.com", "pass123", "patient")
    bob_token = register_and_login("Bob", "bob@example.com", "pass123", "patient")

    alice_appt = client.post(
        "/appointments",
        json={"date": future_date(1), "reason": "Checkup", "doctor": "Dr. Kayitesi"},
        headers=auth_header(alice_token),
    ).json()

    res = client.get(f"/appointments/{alice_appt['id']}", headers=auth_header(bob_token))
    assert res.status_code == 403


def test_negative_patient_tries_to_mark_served():
    patient_token = register_and_login("Alice", "alice@example.com", "pass123", "patient")
    appt = client.post(
        "/appointments",
        json={"date": future_date(1), "reason": "Checkup", "doctor": "Dr. Kayitesi"},
        headers=auth_header(patient_token),
    ).json()

    res = client.patch(f"/appointments/{appt['id']}/serve", headers=auth_header(patient_token))
    assert res.status_code == 403


def test_negative_fetch_non_existent_appointment_id():
    token = register_and_login("Alice", "alice@example.com", "pass123", "patient")
    res = client.get("/appointments/9999", headers=auth_header(token))
    assert res.status_code == 404


def test_edge_book_appointment_in_past():
    token = register_and_login("Alice", "alice@example.com", "pass123", "patient")
    res = client.post(
        "/appointments",
        json={"date": past_date(2), "reason": "Past Visit", "doctor": "Dr. Kayitesi"},
        headers=auth_header(token),
    )
    assert res.status_code == 400


def test_edge_duplicate_booking_same_day():
    token = register_and_login("Alice", "alice@example.com", "pass123", "patient")
    target = future_date(3)

    first = client.post(
        "/appointments",
        json={"date": target, "reason": "Morning Visit", "doctor": "Dr. Kayitesi"},
        headers=auth_header(token),
    )
    assert first.status_code == 201

    second = client.post(
        "/appointments",
        json={"date": target, "reason": "Afternoon Visit", "doctor": "Dr. Mugisha"},
        headers=auth_header(token),
    )
    assert second.status_code == 400


def test_edge_invalid_date_format():
    token = register_and_login("Alice", "alice@example.com", "pass123", "patient")
    res = client.post(
        "/appointments",
        json={"date": "31/99/2026", "reason": "Checkup", "doctor": "Dr. Kayitesi"},
        headers=auth_header(token),
    )
    assert res.status_code == 400
    assert "Invalid date format" in res.json()["detail"]


def test_edge_reschedule_to_past_date():
    token = register_and_login("Alice", "alice@example.com", "pass123", "patient")
    appt = client.post(
        "/appointments",
        json={"date": future_date(2), "reason": "Checkup", "doctor": "Dr. Kayitesi"},
        headers=auth_header(token),
    ).json()

    res = client.put(
        f"/appointments/{appt['id']}",
        json={"date": past_date(1)},
        headers=auth_header(token),
    )
    assert res.status_code == 400


def test_edge_cancel_already_cancelled_appointment():
    token = register_and_login("Alice", "alice@example.com", "pass123", "patient")
    appt = client.post(
        "/appointments",
        json={"date": future_date(2), "reason": "Checkup", "doctor": "Dr. Kayitesi"},
        headers=auth_header(token),
    ).json()

    first_cancel = client.delete(f"/appointments/{appt['id']}", headers=auth_header(token))
    assert first_cancel.status_code == 200

    second_cancel = client.delete(f"/appointments/{appt['id']}", headers=auth_header(token))
    assert second_cancel.status_code == 400


def test_edge_mark_already_served_patient_again():
    patient_token = register_and_login("Alice", "alice@example.com", "pass123", "patient")
    staff_token = register_and_login("Staff", "staff@example.com", "pass123", "staff")

    appt = client.post(
        "/appointments",
        json={"date": future_date(1), "reason": "Checkup", "doctor": "Dr. Kayitesi"},
        headers=auth_header(patient_token),
    ).json()

    first_serve = client.patch(f"/appointments/{appt['id']}/serve", headers=auth_header(staff_token))
    assert first_serve.status_code == 200

    second_serve = client.patch(f"/appointments/{appt['id']}/serve", headers=auth_header(staff_token))
    assert second_serve.status_code == 400


def test_edge_rebook_same_day_after_cancellation():
    token = register_and_login("Alice", "alice@example.com", "pass123", "patient")
    target = future_date(4)

    first = client.post(
        "/appointments",
        json={"date": target, "reason": "Initial Visit", "doctor": "Dr. Kayitesi"},
        headers=auth_header(token),
    ).json()

    client.delete(f"/appointments/{first['id']}", headers=auth_header(token))

    rebook = client.post(
        "/appointments",
        json={"date": target, "reason": "Rebooked Visit", "doctor": "Dr. Kayitesi"},
        headers=auth_header(token),
    )
    assert rebook.status_code == 201
    assert rebook.json()["queue_number"] == 2
