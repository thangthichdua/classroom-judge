from tests.conftest import PASSWORD, auth


def register(client, mssv="20237388", email="sv@sis.hust.edu.vn"):
    return client.post(
        "/auth/register",
        json={"full_name": "Phạm Toàn Thắng", "email": email, "password": PASSWORD, "mssv": mssv},
    )


def test_register_login_me(client):
    r = register(client)
    assert r.status_code == 201
    assert r.json()["role"] == "STUDENT"
    assert "password_hash" not in r.json()

    r = client.post("/auth/login", json={"email": "SV@sis.hust.edu.vn", "password": PASSWORD})
    assert r.status_code == 200
    assert "refresh_token" in r.cookies
    me = client.get("/auth/me", headers=auth(r.json()["access_token"]))
    assert me.json()["email"] == "sv@sis.hust.edu.vn"


def test_duplicate_email_or_mssv(client):
    assert register(client).status_code == 201
    assert register(client, mssv="20230001").status_code == 409  # trùng email
    assert register(client, email="khac@sis.hust.edu.vn").status_code == 409  # trùng MSSV


def test_wrong_password_and_unknown_email_look_the_same(client):
    register(client)
    wrong = client.post("/auth/login", json={"email": "sv@sis.hust.edu.vn", "password": "sai-mat-khau"})
    unknown = client.post("/auth/login", json={"email": "khong@co.vn", "password": PASSWORD})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_protected_route_rejects_missing_or_bad_token(client):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers=auth("khong.phai.jwt")).status_code == 401


def test_refresh_rotates_and_reuse_revokes_everything(client):
    register(client)
    client.post("/auth/login", json={"email": "sv@sis.hust.edu.vn", "password": PASSWORD})
    first = client.cookies.get("refresh_token")

    r = client.post("/auth/refresh")
    assert r.status_code == 200
    second = client.cookies.get("refresh_token")
    assert second and second != first

    # Kẻ trộm dùng lại token cũ: bị từ chối, và token mới nhất của người dùng cũng bị thu hồi
    client.cookies.set("refresh_token", first, path="/auth")
    assert client.post("/auth/refresh").status_code == 401
    client.cookies.set("refresh_token", second, path="/auth")
    assert client.post("/auth/refresh").status_code == 401


def test_logout_revokes_refresh_token(client):
    register(client)
    client.post("/auth/login", json={"email": "sv@sis.hust.edu.vn", "password": PASSWORD})
    token = client.cookies.get("refresh_token")
    assert client.post("/auth/logout").status_code == 204
    client.cookies.set("refresh_token", token, path="/auth")
    assert client.post("/auth/refresh").status_code == 401
