import threading
import time
from datetime import date, timedelta
import pytest
import uvicorn
from playwright.sync_api import Page, expect
from main import app, users, tokens, appointments

BASE_URL = "http://127.0.0.1:8001"


@pytest.fixture(scope="session", autouse=True)
def start_server():
    config = uvicorn.Config(app, host="127.0.0.1", port=8001, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    time.sleep(1)
    yield
    server.should_exit = True


@pytest.fixture(autouse=True)
def reset_data():
    users.clear()
    tokens.clear()
    appointments.clear()


def future_date(days: int = 2) -> str:
    return (date.today() + timedelta(days=days)).strftime("%d-%m-%Y")


def register_via_ui(page: Page, name: str, email: str, password: str, role: str = "patient"):
    page.goto(BASE_URL)
    page.get_by_test_id("reg-name").fill(name)
    page.get_by_test_id("reg-email").fill(email)
    page.get_by_test_id("reg-password").fill(password)
    page.get_by_test_id("reg-role").select_option(role)
    page.get_by_test_id("reg-submit").click()
    expect(page.get_by_test_id("auth-message")).to_have_text("Registered! Please log in.")


def test_ui_login_flows(page: Page):
    register_via_ui(page, "Jane Doe", "jane@example.com", "Secret123")

    page.get_by_test_id("login-submit").click()
    expect(page.get_by_test_id("auth-message")).to_have_text("Email and password are required")

    page.get_by_test_id("login-email").fill("jane@example.com")
    page.get_by_test_id("login-password").fill("WrongPass")
    page.get_by_test_id("login-submit").click()
    expect(page.get_by_test_id("auth-message")).to_have_text("Invalid email or password")

    page.get_by_test_id("login-password").fill("Secret123")
    page.get_by_test_id("login-submit").click()
    expect(page.get_by_test_id("welcome-banner")).to_contain_text("Welcome, Jane Doe (patient)")


def test_ui_create_appointment_and_form_validation(page: Page):
    register_via_ui(page, "John Smith", "john@example.com", "Pass1234")
    page.get_by_test_id("login-email").fill("john@example.com")
    page.get_by_test_id("login-password").fill("Pass1234")
    page.get_by_test_id("login-submit").click()

    page.get_by_test_id("appt-submit").click()
    expect(page.get_by_test_id("booking-message")).to_have_text("All appointment fields are required")

    page.get_by_test_id("appt-date").fill("99-99-2026")
    page.get_by_test_id("appt-reason").fill("Checkup")
    page.get_by_test_id("appt-doctor").fill("Dr. Kayitesi")
    page.get_by_test_id("appt-submit").click()
    expect(page.get_by_test_id("booking-message")).to_have_text("Invalid date format. Use DD-MM-YYYY")

    page.get_by_test_id("appt-date").fill(future_date(2))
    page.get_by_test_id("appt-reason").fill("Annual Physical")
    page.get_by_test_id("appt-doctor").fill("Dr. Kayitesi")
    page.get_by_test_id("appt-submit").click()

    expect(page.get_by_test_id("booking-message")).to_have_text("Booked! Queue #1")
    expect(page.get_by_test_id("appt-card-1")).to_contain_text("Annual Physical")


def test_ui_update_and_cancel_appointment(page: Page):
    register_via_ui(page, "Mary Anne", "mary@example.com", "Pass1234")
    page.get_by_test_id("login-email").fill("mary@example.com")
    page.get_by_test_id("login-password").fill("Pass1234")
    page.get_by_test_id("login-submit").click()

    page.get_by_test_id("appt-date").fill(future_date(3))
    page.get_by_test_id("appt-reason").fill("Dental Pain")
    page.get_by_test_id("appt-doctor").fill("Dr. Mugisha")
    page.get_by_test_id("appt-submit").click()

    page.get_by_test_id("edit-input-1").fill("Root Canal Followup")
    page.get_by_test_id("edit-btn-1").click()
    expect(page.get_by_test_id("appt-reason-text-1")).to_have_text("Reason: Root Canal Followup")

    page.get_by_test_id("cancel-btn-1").click()
    expect(page.get_by_test_id("appt-status-1")).to_have_text("Status: cancelled")
