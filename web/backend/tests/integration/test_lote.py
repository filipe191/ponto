"""Lançamento de vários horários de uma vez: tipos pela regra do relógio e tudo ou nada."""

from datetime import datetime, timedelta, timezone

from tests.integration.conftest import ORIGIN, add_employee, login, new_company


def _lote(client, emp: int, *ts: str):
    return client.post(
        "/api/admin/punches/lote",
        json={"employee_id": emp, "ts": list(ts), "note": "Comprovantes"},
        headers=ORIGIN,
    )


def _tipos(client, emp: int, month: str) -> dict[str, str]:
    """Dia → tipos das batidas na ordem, ex.: {"2026-11-23": "ESES"}."""
    days = client.get(f"/api/admin/report?employee={emp}&month={month}").json()["days"]
    return {d["date"]: "".join(p["type"][0].upper() for p in d["punches"]) for d in days if d["punches"]}


def _empresa(superadmin, nome: str) -> tuple:
    _, adm = new_company(superadmin, nome)
    client = login(adm)
    return client, add_employee(client, "Filipe", "445566")


def test_lote_alterna_e_completa_dia_aberto(superadmin):
    client, emp = _empresa(superadmin, "Lote A")
    dia23 = [f"2026-11-23T{h}:00-03:00" for h in ("07:11", "11:59", "13:19", "17:31")]
    dia27 = [f"2026-11-27T{h}:00-03:00" for h in ("07:00", "11:50", "13:16")]

    response = _lote(client, emp, *dia27, *dia23)  # fora de ordem de propósito
    assert response.status_code == 201, response.text
    assert response.json()["count"] == 7
    assert _tipos(client, emp, "2026-11") == {"2026-11-23": "ESES", "2026-11-27": "ESE"}

    assert _lote(client, emp, "2026-11-27T17:40:00-03:00").status_code == 201
    assert _tipos(client, emp, "2026-11")["2026-11-27"] == "ESES"


def test_lote_repetido_nao_grava_nada(superadmin):
    client, emp = _empresa(superadmin, "Lote B")
    lote = ["2026-11-24T07:05:00-03:00", "2026-11-24T11:59:00-03:00"]
    assert _lote(client, emp, *lote).status_code == 201

    response = _lote(client, emp, "2026-11-25T07:12:00-03:00", *lote)
    assert response.status_code == 409
    assert "24/11/2026 07:05" in response.json()["error"]
    assert _tipos(client, emp, "2026-11") == {"2026-11-24": "ES"}


def test_lote_tudo_ou_nada(superadmin):
    client, emp = _empresa(superadmin, "Lote C")
    amanha = datetime.now(timezone.utc) + timedelta(days=1)

    response = _lote(client, emp, "2026-11-02T08:00:00-03:00", amanha.isoformat())
    assert response.status_code == 400
    assert "futuro" in response.json()["error"]
    assert _tipos(client, emp, "2026-11") == {}

    assert client.post("/api/admin/closures", json={"month": "2026-10", "employee_id": emp}, headers=ORIGIN).status_code == 200
    assert _lote(client, emp, "2026-11-03T08:00:00-03:00", "2026-10-01T08:00:00-03:00").status_code == 400
    assert _tipos(client, emp, "2026-11") == {}


def test_lote_com_funcionario_de_outra_empresa(superadmin):
    client_a, ana = _empresa(superadmin, "Lote D")
    client_b, _ = _empresa(superadmin, "Lote E")
    assert _lote(client_a, ana, "2026-11-24T07:05:00-03:00").status_code == 201

    response = _lote(client_b, ana, "2026-11-24T07:05:00-03:00")
    assert response.status_code == 400  # sem revelar que a outra empresa tem batida nesse horário
    assert response.json()["error"] == "Funcionário inválido"
