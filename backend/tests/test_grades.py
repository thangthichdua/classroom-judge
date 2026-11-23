from datetime import date

import pytest

from app import formula
from app.schemas import HP_NAMES, QT_NAMES
from tests.test_assignments import CODING, post
from tests.test_classrooms import create_class


def calc(text, names=HP_NAMES, **values):
    return formula.evaluate(formula.parse(text, names), {k: float(v) for k, v in values.items()})


def test_excel_like_formulas():
    v = dict(TC=8, BT=6, DD=10, GK=7, CK=5, QT=7.75)
    assert calc("=ROUND(0,3*QT + 0,7*CK; 1)", **v) == 5.8  # kiểu Excel tiếng Việt: dấu phẩy thập phân, ";" ngăn đối số
    assert calc("=round(0.3*qt + 0.7*ck, 1)", **v) == 5.8  # kiểu dấu chấm, chữ thường
    assert calc("=ROUND(2.25; 1)", **v) == 2.3  # làm tròn nửa lên như Excel, không như round() của Python
    assert calc("=IF(CK < 3; 0; ROUND(0,4*QT + 0,6*CK; 2))", **v) == 6.1
    assert calc("=IF(AND(GK>=5; CK<>0); MAX(GK; CK); 0)", **v) == 7
    assert calc("=AVERAGE(TC; BT; DD) + 2^2", **v) == 12
    assert calc("=GK / (CK - 5)", **v) is None  # chia cho 0 thì để trống, không làm hỏng cả bảng
    for bad in ("=QT", "=XYZ + 1", "=__import__('os')", "=TC.real", "=ROUND(TC", "=TC + 'a'", "="):
        with pytest.raises(formula.FormulaError):
            formula.parse(bad, QT_NAMES)


def test_gradebook_flow(client, lecturer, student):
    gv = lecturer()
    maxes = {"max_tc": "1", "max_bt": "3", "max_dd": "1", "max_gk": "5", "max_ck": "10", "max_qt": "10", "max_hp": "10"}
    room = create_class(client, gv, grade_max=maxes)
    base = f"/classrooms/{room['id']}"
    sv1, id1 = student("20230001")
    sv2, id2 = student("20230002")
    for h in (sv1, sv2):
        client.post("/classrooms/join", json={"join_code": room["join_code"]}, headers=h)

    g = client.get(f"{base}/grades", headers=gv).json()
    assert g["scheme"]["max_gk"] == "5.00" and [r["dd"] for r in g["rows"]] == [1.0, 1.0]  # điểm danh mặc định tối đa
    assert g["rows"][0]["tc"] is None and g["rows"][0]["bt"] is None

    # Điểm danh hôm nay: sinh viên 2 vắng
    today = date.today().isoformat()
    day = client.get(f"{base}/attendance/{today}", headers=gv).json()
    assert day["saved"] is False and {r["status"] for r in day["records"]} == {"PRESENT"}
    marks = [{"student_id": id1, "status": "PRESENT"}, {"student_id": id2, "status": "ABSENT"}]
    r = client.put(f"{base}/attendance/{today}", json={"records": marks}, headers=gv)
    assert r.status_code == 200 and r.json()["saved"] is True
    assert client.get(f"{base}/attendance", headers=gv).json() == [{"date": today, "present": 1, "late": 0, "excused": 0, "absent": 1}]

    # Nhập điểm, công thức theo lớp
    scheme = {**maxes, "formula_qt": "=ROUND(TC + BT + DD + GK; 1)", "formula_hp": "=ROUND(0,5*QT + 0,5*CK; 1)"}
    assert client.put(f"{base}/grades/scheme", json=scheme, headers=gv).status_code == 200
    r = client.patch(f"{base}/grades/{id2}", json={"tc": "0.5", "dd": "0", "gk": "4", "ck": "6"}, headers=gv)
    assert r.status_code == 200, r.text
    row = r.json()
    assert (row["qt"], row["hp"], row["attendance"]["absent"]) == (4.5, 5.3, 1)  # 0,5+0+0+4 = 4,5; (4,5+6)/2 = 5,25
    assert client.patch(f"{base}/grades/{id2}", json={"gk": "5.5"}, headers=gv).status_code == 422  # vượt tối đa 5
    assert client.patch(f"{base}/grades/{id2}", json={"dd": None}, headers=gv).json()["dd"] == 1.0  # xóa thì về tối đa

    # Bài tập đã giao nhưng chưa có điểm: điểm bài tập 0
    post(client, room, gv, CODING)
    assert client.get(f"{base}/grades", headers=gv).json()["rows"][0]["bt"] == 0.0

    bad = client.put(f"{base}/grades/scheme", json={**scheme, "formula_qt": "=TC + HP"}, headers=gv)
    assert bad.status_code == 422 and "Điểm quá trình" in bad.text
    # Sinh viên chỉ thấy dòng của mình, không sửa được điểm, không xem được điểm danh cả lớp
    mine = client.get(f"{base}/grades", headers=sv2).json()
    assert [r["student_id"] for r in mine["rows"]] == [id2]
    assert client.patch(f"{base}/grades/{id2}", json={"tc": "1"}, headers=sv2).status_code == 403
    assert client.get(f"{base}/attendance/{today}", headers=sv1).status_code == 403
