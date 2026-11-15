"""I token passati nell'indirizzo (?token=<JWT> dal Portal) non finiscono nei log."""
from pathlib import Path

from starlette.datastructures import QueryParams

from backend.middleware.logging_middleware import redact_query

REPO = Path(__file__).resolve().parents[2]


def test_token_is_redacted_other_params_kept():
    out = redact_query(QueryParams("token=eyJhbGciOi.secret.sig&lang=it&Access_Token=x"))
    assert "eyJ" not in out and "secret" not in out
    assert out == "token=***&lang=it&Access_Token=***"


def test_uvicorn_access_log_is_off():
    """Il log di accesso di uvicorn scrive l'indirizzo intero, token compreso."""
    for name in ['run_service.py']:
        text = (REPO / name).read_text(encoding="utf-8")
        assert "access_log=True" not in text, name
        assert text.count("uvicorn.run(") == text.count("access_log=False"), name
