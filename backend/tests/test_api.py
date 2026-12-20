"""Backend API tests (Phase 4). Every test uses an in-memory MongoDB (mongomock): nothing is ever
written to the real Atlas database. The real Phase 3 model artifacts are loaded read-only.

Run from the backend/ folder:   python -m pytest -v tests/test_api.py
"""
from datetime import timedelta

import jwt
import mongomock
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.db import METRICS, PREDICTIONS, USERS, utcnow
from app.main import create_app
from app.model_service import ModelService
from app.settings import Settings
from pipeline import config

SECRET = "test-secret-that-is-long-enough-for-hs256-0123456789"
FRONTEND = "http://localhost:3000"
ADMIN = {"username": "rootadmin", "password": "Adm1nPassword!"}
USER_PW = "Str0ngPassw0rd"
needs_model = pytest.mark.skipif(not (config.MODEL_JOBLIB.exists() and config.METRICS_JSON.exists()),
                                 reason="Phase 3 artifacts not built")

POSTING = {"title": "Data Entry Clerk (Work From Home)",
           "description": "Earn $5000 weekly working from home. No experience needed. Send your bank details.",
           "location": "US, TX, Houston", "salary_range": "4000-5000", "employment_type": "Part-time",
           "telecommuting": True, "has_company_logo": False, "has_questions": False}
GENUINE = {"title": "Senior Software Engineer",
           "company_profile": "We are a fast-growing SaaS company building analytics tools for retailers.",
           "description": "You will design and build scalable backend services in Python and Go, review code, "
                          "and mentor junior engineers in an agile team.",
           "requirements": "5+ years of backend development, experience with PostgreSQL and AWS.",
           "benefits": "Health insurance, 401k matching, 25 days paid vacation.",
           "location": "US, NY, New York", "employment_type": "Full-time", "required_experience": "Mid-Senior level",
           "required_education": "Bachelor's Degree", "industry": "Computer Software", "function": "Engineering",
           "has_company_logo": True, "has_questions": True}


def make_settings(**overrides) -> Settings:
    values = dict(mongodb_uri="mongodb://never-used-in-tests:27017", mongodb_db="test", jwt_secret=SECRET,
                  access_token_expire_minutes=30, cors_origins=FRONTEND, admin_username=ADMIN["username"],
                  admin_email="admin@test.example", admin_password=ADMIN["password"])
    values.update(overrides)
    return Settings(_env_file=None, **values)


@pytest.fixture
def db():
    return mongomock.MongoClient(tz_aware=True)["fakejob_test"]


@pytest.fixture
def client(db, tmp_path):
    log = tmp_path / "pipeline.log"
    log.write_text("\n".join(f"line {i}" for i in range(50)) + "\n", encoding="utf-8")
    app = create_app(make_settings(pipeline_log_path=log), db=db)
    with TestClient(app) as c:                       # runs the lifespan (model load, indexes, seeding)
        yield c


def register(client, username="alice", email=None, password=USER_PW):
    return client.post("/register", json={"username": username, "email": email or f"{username}@example.com",
                                          "password": password})


def login(client, username, password):
    return client.post("/token", data={"username": username, "password": password})


def auth(client, username="alice", password=USER_PW, create=True):
    if create:
        assert register(client, username).status_code == 201
    token = login(client, username, password).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def admin_auth(client):
    return {"Authorization": f"Bearer {login(client, ADMIN['username'], ADMIN['password']).json()['access_token']}"}


# ----------------------------------------------------------------------------- settings
def test_settings_reject_weak_secret_and_wildcard_cors():
    with pytest.raises(ValueError, match="at least 32"):
        make_settings(jwt_secret="short")
    with pytest.raises(ValueError, match="no '\\*'"):
        make_settings(cors_origins="*")
    with pytest.raises(ValueError):
        make_settings(access_token_expire_minutes=120)          # must stay 15-30 minutes


# ----------------------------------------------------------------------------- registration (C1)
def test_register_hashes_password_and_never_returns_it(client, db):
    r = register(client)
    assert r.status_code == 201
    body = r.json()
    assert body["username"] == "alice" and body["role"] == "user" and "password" not in str(body)
    stored = db[USERS].find_one({"username": "alice"})
    assert stored["password_hash"].startswith("$argon2id$") and USER_PW not in str(stored)


def test_register_rejects_duplicates(client):
    assert register(client).status_code == 201
    r = register(client, "ALICE", email="other@example.com")                 # username is case-insensitive
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict"
    assert register(client, "bob", email="ALICE@example.com").status_code == 409


@pytest.mark.parametrize("password", ["short1A", "alllowercase1", "ALLUPPERCASE1", "NoDigitsHere", "Alice12345x"])
def test_register_enforces_password_strength_without_echoing_it(client, password):
    r = register(client, password=password)
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    assert password not in r.text


def test_register_validates_email_and_username(client):
    assert client.post("/register", json={"username": "ok_user", "email": "not-an-email",
                                          "password": USER_PW}).status_code == 422
    assert client.post("/register", json={"username": "bad user!", "email": "a@example.com",
                                          "password": USER_PW}).status_code == 422
    assert client.post("/register", json={"username": "x_user", "email": "x@example.com", "password": USER_PW,
                                          "role": "admin"}).status_code == 422          # cannot self-assign admin


# ----------------------------------------------------------------------------- login and JWT (C2, C3)
def test_login_returns_short_lived_jwt_with_id_role_and_expiry(client, db):
    register(client)
    r = login(client, "alice", USER_PW)
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer" and body["expires_in"] == 30 * 60 and body["role"] == "user"
    payload = jwt.decode(body["access_token"], SECRET, algorithms=["HS256"])
    assert payload["sub"] == str(db[USERS].find_one({"username": "alice"})["_id"]) and payload["role"] == "user"
    assert 29 * 60 <= payload["exp"] - payload["iat"] <= 30 * 60
    assert login(client, "alice@example.com", USER_PW).status_code == 200            # email works too


def test_failed_logins_are_generic(client):
    register(client)
    wrong_pw, no_user = login(client, "alice", "Wrong-Passw0rd"), login(client, "nobody", USER_PW)
    assert wrong_pw.status_code == no_user.status_code == 401
    assert wrong_pw.json() == no_user.json() == {"error": {"code": "not_authenticated",
                                                           "message": "Incorrect username or password"}}


def _token(sub, role="user", minutes=30, secret=SECRET):
    now = utcnow()
    return jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + timedelta(minutes=minutes)}, secret,
                      algorithm="HS256")


def test_protected_routes_reject_missing_invalid_and_expired_tokens(client, db):
    register(client)
    uid = str(db[USERS].find_one({"username": "alice"})["_id"])
    cases = {"missing": {}, "garbage": {"Authorization": "Bearer not.a.jwt"},
             "expired": {"Authorization": f"Bearer {_token(uid, minutes=-1)}"},
             "wrong secret": {"Authorization": f"Bearer {_token(uid, secret='x' * 40)}"},
             "unknown user": {"Authorization": f"Bearer {_token('64b7f0c2a1b2c3d4e5f60718')}"}}
    for route, method in [("/users/me", "get"), ("/predict", "post"), ("/metrics", "get"),
                          ("/predictions", "get"), ("/pipeline/stages", "get")]:
        for name, headers in cases.items():
            r = client.request(method.upper(), route, headers=headers, json=POSTING if method == "post" else None)
            assert r.status_code == 401, (route, name)
            assert r.headers.get("www-authenticate") == "Bearer"
    r = client.get("/users/me", headers=cases["expired"])
    assert r.json()["error"]["message"] == "Token has expired"


def test_deactivated_user_cannot_log_in_or_use_old_token(client, db):
    headers = auth(client)
    db[USERS].update_one({"username": "alice"}, {"$set": {"is_active": False}})
    assert client.get("/users/me", headers=headers).status_code == 401
    assert login(client, "alice", USER_PW).status_code == 401


# ----------------------------------------------------------------------------- RBAC (C4)
def test_first_admin_is_seeded_once(client, db):
    assert db[USERS].count_documents({"role": "admin"}) == 1
    assert client.get("/users/me", headers=admin_auth(client)).json()["role"] == "admin"


def test_admin_routes_return_403_for_users_and_200_for_admins(client):
    user, admin = auth(client), admin_auth(client)
    for method, route in [("get", "/admin/users"), ("get", "/admin/predictions"), ("get", "/admin/logs"),
                          ("get", "/admin/model"), ("post", "/admin/model/reload")]:
        r = getattr(client, method)(route, headers=user)
        assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden", route
    assert client.get("/admin/users", headers=admin).status_code == 200
    assert client.get("/admin/users").status_code == 401                            # no token at all


def test_admin_manages_users(client, db):
    admin = admin_auth(client)
    auth(client, "bob")
    bob_id = str(db[USERS].find_one({"username": "bob"})["_id"])
    users = client.get("/admin/users", params={"role": "user", "search": "bo"}, headers=admin).json()
    assert users["total"] == 1 and users["items"][0]["username"] == "bob"
    r = client.put(f"/admin/users/{bob_id}", json={"role": "admin"}, headers=admin)
    assert r.status_code == 200 and r.json()["role"] == "admin"
    assert client.put(f"/admin/users/{bob_id}", json={}, headers=admin).status_code == 422
    admin_id = str(db[USERS].find_one({"username": ADMIN["username"]})["_id"])
    assert client.put(f"/admin/users/{admin_id}", json={"is_active": False}, headers=admin).status_code == 409
    assert client.delete(f"/admin/users/{admin_id}", headers=admin).status_code == 409
    assert client.delete(f"/admin/users/{bob_id}", headers=admin).status_code == 204
    assert client.get(f"/admin/users/{bob_id}", headers=admin).status_code == 404
    assert client.get("/admin/users/not-an-id", headers=admin).status_code == 400


def test_role_change_takes_effect_immediately(client, db):
    headers = auth(client)
    assert client.get("/admin/users", headers=headers).status_code == 403
    db[USERS].update_one({"username": "alice"}, {"$set": {"role": "admin"}})
    assert client.get("/admin/users", headers=headers).status_code == 200          # role read from the database


# ----------------------------------------------------------------------------- prediction (B4)
@needs_model
def test_predict_returns_label_and_confidence_and_saves_the_prediction(client, db):
    headers = auth(client)
    r = client.post("/predict", json=POSTING, headers=headers)
    assert r.status_code == 200
    body = r.json()
    res = body["result"]
    assert res["label"] in {"fraudulent", "genuine"} and 0 <= res["fraud_probability"] <= 1
    assert res["is_fraudulent"] == (res["fraud_probability"] >= res["threshold"])
    assert res["confidence"] == pytest.approx(res["fraud_probability"] if res["is_fraudulent"]
                                              else 1 - res["fraud_probability"], abs=1e-6)
    saved = db[PREDICTIONS].find_one()
    assert saved["username"] == "alice" and saved["input"]["title"] == POSTING["title"]
    assert saved["result"] == res and saved["created_at"] is not None
    assert saved["user_id"] == db[USERS].find_one({"username": "alice"})["_id"]


@needs_model
def test_model_is_loaded_once_and_uses_the_phase3_threshold(client):
    import joblib
    bundle = joblib.load(config.MODEL_JOBLIB)
    svc = client.app.state.model_service
    loaded_at = svc.loaded_at
    headers = auth(client)
    for _ in range(3):
        client.post("/predict", json=GENUINE, headers=headers)
    assert svc.loaded_at == loaded_at                                       # not reloaded per request
    assert svc.info()["model_version"] == bundle["model_version"]
    assert svc.info()["threshold"] == bundle["threshold"] and bundle["model_name"] == "linear_svm_balanced"


@needs_model
def test_obvious_scam_scores_higher_than_detailed_genuine_posting(client):
    headers = auth(client)
    scam = client.post("/predict", json=POSTING, headers=headers).json()["result"]["fraud_probability"]
    real = client.post("/predict", json=GENUINE, headers=headers).json()["result"]["fraud_probability"]
    assert scam > real


# ----------------------------------------------------------------------------- analysis (explanations, risk, rules, guidance)
@needs_model
def test_predict_adds_a_separate_analysis_without_changing_the_result(client, db):
    headers = auth(client)
    body = client.post("/predict", json=POSTING, headers=headers).json()
    svc = client.app.state.model_service
    assert body["result"] == svc.predict(POSTING)                       # the prediction itself is unchanged
    assert set(body["result"]) == {"label", "is_fraudulent", "fraud_probability", "confidence", "threshold",
                                   "model_version"}
    a = body["analysis"]
    assert a["risk"]["source"] == "model" and a["warnings"]["source"] == "rule"
    assert a["manual_review"]["source"] == "rule"
    assert (a["risk"]["level"] == "high") == body["result"]["is_fraudulent"]
    assert a["explanation"]["probability_from_models"] == pytest.approx(body["result"]["fraud_probability"], abs=1e-6)
    assert a["explanation"]["towards_fraudulent"] and a["explanation"]["limitations"]
    assert {w["rule_id"] for w in a["warnings"]["warnings"]} >= {"bank_details", "income_promise"}
    assert a["manual_review"]["recommended"] is True
    assert a["guidance"]["items"][0]["trigger"] == "rule"
    saved = db[PREDICTIONS].find_one()
    assert saved["analysis"]["analysis_version"] == a["analysis_version"] and saved["result"] == body["result"]
    assert client.get(f"/predictions/{body['id']}", headers=headers).json()["analysis"] == a


@needs_model
def test_negated_fee_mention_is_not_a_warning_through_the_api(client):
    headers = auth(client)
    posting = {**GENUINE, "description": GENUINE["description"] + " We never charge recruitment fees."}
    a = client.post("/predict", json=posting, headers=headers).json()["analysis"]
    assert a["warnings"]["warnings"] == [] and a["manual_review"]["recommended"] is False
    assert [w["rule_id"] for w in a["warnings"]["ignored_negated"]] == ["named_fee"]


def test_old_predictions_without_analysis_still_work(client, db):
    headers = auth(client)
    user = db[USERS].find_one({"username": "alice"})
    now = utcnow()
    old_id = db[PREDICTIONS].insert_one({                                # shape of records saved before this feature
        "user_id": user["_id"], "username": "alice", "input": POSTING,
        "result": {"label": "fraudulent", "is_fraudulent": True, "fraud_probability": 0.9, "confidence": 0.9,
                   "threshold": 0.4712, "model_version": "old"},
        "feedback": None, "notes": None, "created_at": now, "updated_at": now}).inserted_id
    one = client.get(f"/predictions/{old_id}", headers=headers)
    assert one.status_code == 200 and one.json()["analysis"] is None
    assert client.get("/predictions", headers=headers).json()["items"][0]["analysis"] is None
    upd = client.put(f"/predictions/{old_id}", json={"feedback": "fraudulent"}, headers=headers)
    assert upd.status_code == 200 and "analysis" not in db[PREDICTIONS].find_one({"_id": old_id})


@needs_model
def test_analysis_cannot_be_edited_and_explanation_failure_keeps_the_prediction(client, db, monkeypatch):
    headers = auth(client)
    pid = client.post("/predict", json=GENUINE, headers=headers).json()["id"]
    assert client.put(f"/predictions/{pid}", json={"analysis": {}}, headers=headers).status_code == 422
    svc = client.app.state.model_service
    monkeypatch.setattr(svc, "explain", lambda posting: (_ for _ in ()).throw(RuntimeError("boom")))
    r = client.post("/predict", json=GENUINE, headers=headers)
    assert r.status_code == 200 and r.json()["analysis"]["explanation"] is None
    assert r.json()["analysis"]["risk"]["level"] in {"low", "uncertain", "high"}
    assert r.json()["result"] == svc.predict(GENUINE)


@needs_model
@pytest.mark.skipif(not config.VALIDATED_CSV.exists(), reason="validated.csv not built")
def test_api_predictions_reproduce_the_saved_test_scores():
    """Raw test postings through the API code path give the same scores as Phase 3's evaluation."""
    from pipeline.clean import load_validated
    svc = ModelService(config.MODEL_JOBLIB)
    svc.load()
    raw = load_validated(config.VALIDATED_CSV).set_index(config.ID_COL)
    saved = pd.read_csv(config.TEST_PREDICTIONS_CSV).sample(40, random_state=1)
    for _, row in saved.iterrows():
        posting = {k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in raw.loc[int(row.job_id)].items()}
        assert svc.predict(posting)["fraud_probability"] == pytest.approx(row.score, abs=1e-6)


def test_predict_validates_input(client):
    headers = auth(client)
    bad = [{k: v for k, v in POSTING.items() if k != "title"}, {**POSTING, "description": "   "},
           {**POSTING, "unexpected": 1}, {**POSTING, "telecommuting": "maybe"}, {**POSTING, "title": "x" * 301}]
    for body in bad:
        r = client.post("/predict", json=body, headers=headers)
        assert r.status_code == 422 and r.json()["error"]["details"], body


def test_predict_returns_503_when_the_model_is_not_loaded(db):
    app = create_app(make_settings(model_path=config.ARTIFACTS_DIR / "does-not-exist.joblib"), db=db)
    with TestClient(app) as c:
        headers = auth(c)
        r = c.post("/predict", json=POSTING, headers=headers)
        assert r.status_code == 503 and r.json()["error"]["code"] == "model_not_ready"
        assert c.get("/health").json()["model_loaded"] is False
        assert db[PREDICTIONS].count_documents({}) == 0


# ----------------------------------------------------------------------------- CRUD on predictions (B6)
@needs_model
def test_prediction_crud_and_query_parameters(client):
    headers = auth(client)
    created = client.post("/predictions", json=POSTING, headers=headers)
    assert created.status_code == 201
    pid = created.json()["id"]
    client.post("/predict", json=GENUINE, headers=headers)
    client.post("/predict", json=GENUINE, headers=headers)

    page = client.get("/predictions", params={"limit": 2, "skip": 0}, headers=headers).json()
    assert page["total"] == 3 and len(page["items"]) == 2 and page["limit"] == 2
    oldest = client.get("/predictions", params={"sort": "oldest", "limit": 1}, headers=headers).json()
    assert oldest["items"][0]["id"] == pid
    label = created.json()["result"]["label"]
    filtered = client.get("/predictions", params={"label": label}, headers=headers).json()
    assert all(p["result"]["label"] == label for p in filtered["items"])

    assert client.get(f"/predictions/{pid}", headers=headers).json()["input"]["title"] == POSTING["title"]
    r = client.put(f"/predictions/{pid}", json={"feedback": "fraudulent", "notes": "asked for bank details"},
                   headers=headers)
    assert r.status_code == 200 and r.json()["feedback"] == "fraudulent" and r.json()["updated_at"]
    assert client.get("/predictions", params={"has_feedback": True}, headers=headers).json()["total"] == 1
    assert client.put(f"/predictions/{pid}", json={"feedback": "maybe"}, headers=headers).status_code == 422
    assert client.put(f"/predictions/{pid}", json={"result": {}}, headers=headers).status_code == 422

    assert client.delete(f"/predictions/{pid}", headers=headers).status_code == 204
    assert client.get(f"/predictions/{pid}", headers=headers).status_code == 404
    assert client.delete(f"/predictions/{pid}", headers=headers).status_code == 404
    assert client.get("/predictions/not-an-id", headers=headers).status_code == 400
    assert client.get("/predictions", params={"limit": 500}, headers=headers).status_code == 422


@needs_model
def test_users_cannot_see_or_change_other_users_predictions(client):
    alice, bob = auth(client, "alice"), auth(client, "bob")
    pid = client.post("/predict", json=POSTING, headers=alice).json()["id"]
    assert client.get(f"/predictions/{pid}", headers=bob).status_code == 404
    assert client.put(f"/predictions/{pid}", json={"notes": "x"}, headers=bob).status_code == 404
    assert client.delete(f"/predictions/{pid}", headers=bob).status_code == 404
    assert client.get("/predictions", headers=bob).json()["total"] == 0
    admin = admin_auth(client)
    logs = client.get("/admin/predictions", params={"username": "alice"}, headers=admin).json()
    assert logs["total"] == 1 and logs["items"][0]["id"] == pid                    # admin sees all users' logs
    assert client.get(f"/predictions/{pid}", headers=admin).status_code == 200


# ----------------------------------------------------------------------------- metrics (B5)
@needs_model
def test_metrics_are_stored_in_mongodb_and_served_securely(client, db):
    stored = db[METRICS].find_one()
    assert stored is not None and stored["model_version"] and stored["evaluated_at"] and stored["stored_at"]
    headers = auth(client)
    m = client.get("/metrics", headers=headers).json()
    assert m["model_version"] == client.app.state.model_service.info()["model_version"]
    for k in ("accuracy", "precision", "recall", "f1"):
        assert 0 <= m["metrics"][k] <= 1
    cm = m["metrics"]["confusion_matrix"]
    assert cm["tn"] + cm["fp"] + cm["fn"] + cm["tp"] == m["test_set"]["rows"] == 3_519
    assert len(m["roc_curve"]["fpr"]) == len(m["roc_curve"]["tpr"]) > 2
    assert "_id" not in m
    history = client.get("/metrics/history", headers=headers).json()
    assert len(history) == 1 and history[0]["f1"] == m["metrics"]["f1"]
    assert client.get("/metrics", params={"model_version": "nope"}, headers=headers).status_code == 404


@needs_model
def test_metrics_sync_is_idempotent(client, db):
    client.post("/admin/model/reload", headers=admin_auth(client))
    assert db[METRICS].count_documents({}) == 1


# ----------------------------------------------------------------------------- pipeline stages
@needs_model
def test_pipeline_stage_endpoints(client):
    headers = auth(client)
    stages = client.get("/pipeline/stages", headers=headers).json()
    assert [s["stage"] for s in stages] == [1, 2, 3, 4, 5]
    assert all(s["status"] == "completed" for s in stages)
    assert stages[0]["summary"]["rows"] == 17_880 and stages[1]["summary"]["rows_after"] == 17_599
    assert stages[3]["summary"]["selected_model"] == "linear_svm_balanced"

    ok = client.post("/pipeline/gather/validate", json={"job_id": 5, "title": "Engineer", "telecommuting": 0,
                                                         "has_company_logo": 1, "has_questions": 0, "fraudulent": 0},
                     headers=headers).json()
    assert ok["valid"] is True
    bad = client.post("/pipeline/gather/validate", json={"job_id": -1, "title": " ", "telecommuting": 2},
                      headers=headers).json()
    assert bad["valid"] is False and len(bad["errors"]) >= 3

    cleaned = client.post("/pipeline/clean", json={**POSTING, "title": "Data&amp;Entry  CLERK"},
                          headers=headers).json()["cleaned"]
    assert cleaned["title_clean"] == "data&entry clerk" and cleaned["country"] == "US"
    assert cleaned["salary_status"] == "valid_range" and cleaned["is_missing_company_profile"] == 1
    assert "fraudulent" not in cleaned and "job_id" not in cleaned

    feats = client.post("/pipeline/features", json=POSTING, headers=headers).json()
    assert feats["n_features_total"] == 55_599 and feats["n_active_features"] > 10
    assert feats["top_text_terms"] and set(feats["salary_features"]) == set(config.OUTLIER_COLS)


# ----------------------------------------------------------------------------- admin model/logs
@needs_model
def test_admin_model_info_reload_and_logs(client):
    admin = admin_auth(client)
    info = client.get("/admin/model", headers=admin).json()
    assert info["loaded"] and info["model_name"] == "linear_svm_balanced" and info["trained_rows"] == 13_867
    reloaded = client.post("/admin/model/reload", headers=admin).json()
    assert reloaded["model_version"] == info["model_version"] and reloaded["threshold"] == info["threshold"]
    logs = client.get("/admin/logs", params={"lines": 5}, headers=admin).json()
    assert logs["lines"] == [f"line {i}" for i in range(45, 50)]


def test_failed_reload_keeps_the_previous_model(client):
    admin = admin_auth(client)
    svc = client.app.state.model_service
    before = svc.info()
    svc.model_path = config.ARTIFACTS_DIR / "missing.joblib"
    r = client.post("/admin/model/reload", headers=admin)
    assert r.status_code == 503
    assert svc.info()["model_version"] == before["model_version"]


# ----------------------------------------------------------------------------- errors, CORS, health
def test_error_shape_for_unknown_routes_and_methods(client):
    r = client.get("/no-such-route")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    assert client.delete("/register").status_code == 405


def test_unexpected_errors_return_generic_500(db):
    app = create_app(make_settings(), db=db)

    @app.get("/boom")
    def boom():
        raise RuntimeError("secret internal detail")

    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.get("/boom")
    assert r.status_code == 500 and "secret internal detail" not in r.text
    assert r.json()["error"]["code"] == "internal_error"


def test_cors_allows_only_the_frontend_origin(client):
    pre = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "Authorization"}
    ok = client.options("/predict", headers={"Origin": FRONTEND, **pre})
    assert ok.headers.get("access-control-allow-origin") == FRONTEND
    bad = client.options("/predict", headers={"Origin": "https://evil.example", **pre})
    assert "access-control-allow-origin" not in bad.headers
    assert "access-control-allow-origin" not in client.get("/health", headers={"Origin": "https://evil.example"}).headers


def test_health_is_public_and_reveals_no_data(client):
    r = client.get("/health")
    assert r.status_code == 200 and set(r.json()) == {"status", "database", "model_loaded"}


def test_tests_never_touch_a_real_database(client):
    assert isinstance(client.app.state.db.client, mongomock.MongoClient)
