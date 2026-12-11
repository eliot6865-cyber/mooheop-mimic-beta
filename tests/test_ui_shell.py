from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_ui_route_serves_the_29_panel_shell():
    response = client.get("/ui")
    assert response.status_code == 200
    assert "무협 RPG 베타" in response.text
    assert 'id="panel-navigation"' in response.text


def test_ui_static_assets_are_served():
    script = client.get("/static/app.js")
    stylesheet = client.get("/static/styles.css")
    assert script.status_code == 200
    assert stylesheet.status_code == 200
    assert script.text.count('["') >= 29
    assert "panel-link" in script.text


def test_ui_shell_exposes_keyboard_navigation_and_live_panel_title():
    response = client.get("/ui")
    assert 'class="skip-link" href="#main-content"' in response.text
    assert 'aria-label="29개 게임 패널"' in response.text
    assert 'id="panel-title" aria-live="polite"' in response.text
    stylesheet = client.get("/static/styles.css")
    assert ".skip-link:focus" in stylesheet.text
    assert ":focus-visible" in stylesheet.text
