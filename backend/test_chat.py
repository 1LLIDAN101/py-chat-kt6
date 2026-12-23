import re
import time
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from main import app, manager


@pytest.fixture
def client():
    manager.active_connections.clear()
    with TestClient(app) as c:
        yield c
    manager.active_connections.clear()


def receive(ws, kind, contains=None):
    # сообщения о входе других участников могут прийти раньше нужного
    for _ in range(30):
        msg = ws.receive_json()
        if msg["type"] == kind and (contains is None or contains in msg["text"]):
            return msg
    raise AssertionError(f"Не дождались сообщения {kind}")


def wait_disconnect(name):
    for _ in range(40):
        if name not in manager.active_connections:
            return
        time.sleep(0.05)
    assert name not in manager.active_connections


def test_1_1_connect_adds_to_manager(client):
    with client.websocket_connect("/ws/Ruslan") as ws:
        receive(ws, "system", "вошёл")
        assert "Ruslan" in manager.active_connections


def test_1_2_disconnect_removes_from_manager(client):
    with client.websocket_connect("/ws/Ruslan") as ws:
        receive(ws, "system", "вошёл")
        assert "Ruslan" in manager.active_connections
    wait_disconnect("Ruslan")


def test_1_3_message_received_by_all(client):
    with client.websocket_connect("/ws/Polina") as a:
        receive(a, "system", "вошёл")
        with client.websocket_connect("/ws/Denis") as b:
            receive(b, "system", "вошёл")
            with client.websocket_connect("/ws/Ksenia") as c:
                receive(c, "system", "вошёл")

                a.send_json({"text": "Привет всем"})

                for ws in (a, b, c):
                    msg = receive(ws, "message")
                    assert msg["username"] == "Polina"
                    assert msg["text"] == "Привет всем"


def test_1_4_message_after_one_left(client):
    with client.websocket_connect("/ws/Polina") as a:
        receive(a, "system", "вошёл")
        with client.websocket_connect("/ws/Ksenia") as c:
            receive(c, "system", "вошёл")
            with client.websocket_connect("/ws/Denis") as b:
                receive(b, "system", "вошёл")

            # Денис закрывается вместе с этим блоком
            wait_disconnect("Denis")

            a.send_json({"text": "Проверка после выхода"})

            assert receive(a, "message")["text"] == "Проверка после выхода"
            assert receive(c, "message")["text"] == "Проверка после выхода"
            assert set(manager.active_connections) == {"Polina", "Ksenia"}


def test_1_5_same_username(client):
    with client.websocket_connect("/ws/Ruslan") as first:
        receive(first, "system", "вошёл")

        with client.websocket_connect("/ws/Ruslan") as second:
            msg = second.receive_json()
            assert msg["type"] == "system"
            assert "занято" in msg["text"]

        assert list(manager.active_connections) == ["Ruslan"]

        first.send_json({"text": "проверка связи"})
        msg = receive(first, "message")
        assert msg["username"] == "Ruslan"
        assert msg["text"] == "проверка связи"


def test_2_1_message_structure(client):
    with client.websocket_connect("/ws/Polina") as a:
        receive(a, "system", "вошёл")
        with client.websocket_connect("/ws/Denis") as b:
            receive(b, "system", "вошёл")

            a.send_json({"text": "Привет"})
            msg = receive(b, "message")

            assert set(msg) == {"type", "username", "text", "timestamp"}
            assert msg["type"] == "message"
            assert msg["username"] == "Polina"
            assert msg["text"] == "Привет"


def test_2_2_timestamp_format(client):
    with client.websocket_connect("/ws/Polina") as a:
        receive(a, "system", "вошёл")
        with client.websocket_connect("/ws/Denis") as b:
            receive(b, "system", "вошёл")
            with client.websocket_connect("/ws/Ksenia") as c:
                receive(c, "system", "вошёл")

                system_msg = receive(b, "system")
                a.send_json({"text": "первое сообщение"})
                a.send_json({"text": "второе сообщение"})
                first = receive(b, "message")
                second = receive(b, "message")

                for msg in (system_msg, first, second):
                    assert re.fullmatch(r"\d{2}:\d{2}:\d{2}", msg["timestamp"])
                    datetime.strptime(msg["timestamp"], "%H:%M:%S")


def test_2_3_invalid_json(client):
    with client.websocket_connect("/ws/Polina") as a:
        receive(a, "system", "вошёл")
        with client.websocket_connect("/ws/Denis") as b:
            receive(b, "system", "вошёл")

            a.send_text("это не json {{{")
            error = receive(a, "system", "Некорректное")
            assert error["type"] == "system"

            b.send_json({"text": "всё работает"})
            assert receive(a, "message")["text"] == "всё работает"
            assert receive(b, "message")["text"] == "всё работает"

            a.send_json({"text": "и это тоже"})
            assert receive(b, "message")["text"] == "и это тоже"


def test_2_4_cyrillic_text(client):
    with client.websocket_connect("/ws/Руслан") as a:
        receive(a, "system", "вошёл")
        with client.websocket_connect("/ws/Полина") as b:
            receive(b, "system", "вошёл")

            text = "Привет, мир! Ёжик, щука и ёлка."
            a.send_json({"text": text})
            msg = receive(b, "message")

            assert msg["username"] == "Руслан"
            assert msg["text"] == text
