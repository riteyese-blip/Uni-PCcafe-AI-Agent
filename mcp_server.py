"""수업 ④ 별도 FastMCP 서버. 모든 데이터와 처리 이력은 가상이며 서버 종료 시 초기화."""

import json
from datetime import datetime
from threading import Lock

from fastmcp import FastMCP
import config

mcp = FastMCP("uni-pc")
DB = json.loads(config.STORE_FILE.read_text(encoding="utf8"))
SESSION = DB["session"]
SESSION_CUSTOMER = SESSION["customer"]
ORDERS = DB["payments"]
REQUESTS = []
LOCK = Lock()
BLOCKED = set()
UNAVAILABLE = {"error": "확인 불가"}


def lookup(order_id):
    """접속 고객은 서버가 결정한다. 타인 거래와 없는 거래는 구분해 보여주지 않는다."""
    key = order_id.strip().upper() or SESSION["latest"]
    row = ORDERS.get(key)
    if not row or row.get("payer") != SESSION_CUSTOMER:
        return dict(UNAVAILABLE)
    return {"order_id": key, **row}


def list_orders(customer_id):
    # 원본 함수 유지. 목록은 서버 내부에서만 사용할 수 있다.
    if customer_id != SESSION_CUSTOMER:
        return []
    return [k for k, v in ORDERS.items() if v.get("payer") == customer_id]


@mcp.tool
def get_payment_status(order_id: str = "") -> dict:
    """가상 결제 한 건의 처리 상태만 확인한다. 빈 값은 이번 세션 지정 거래다."""
    row = lookup(order_id)
    if "error" in row:
        return row
    return {"order_id": row["order_id"], "status": row["status"], "type": row["type"]}


def refund_rules(order_id: str, reason: str) -> dict:
    """제5장 조건. 승인 시 재검사한다. 여기서는 상태를 변경하지 않는다."""
    row = lookup(order_id)
    if "error" in row:
        return {"accepted": False, **row}
    kind, status = row.get("type"), row.get("status")
    used = row.get("used")
    allowed = (
        reason in ("any", kind)
        and type(used) is int
        and used == 0
        and (
            (kind in {"normal", "wrong"} and status == "paid")
            or (kind in {"duplicate", "error"} and status == "verified")
        )
    )
    if kind == "duplicate":
        original = lookup(row.get("original") or "INVALID")
        allowed = (
            allowed
            and original.get("status") == "paid"
            and original.get("type") == "normal"
            and original["order_id"] != row["order_id"]
        )
    if not allowed:
        return {"accepted": False, "reason": "already" if status == "refunded" else "review"}
    return {"accepted": True, "order_id": row["order_id"], "kind": kind}


@mcp.tool
def check_refund_eligibility(order_id: str = "", reason: str = "any") -> dict:
    """미사용, 잘못 충전, 중복, 오류의 환불 자격을 확인한다."""
    return refund_rules(order_id, reason)


@mcp.tool
def request_refund(order_id: str, reason: str, approved: bool = False) -> dict:
    """고객 승인 후 해당 가상 거래만 환불한다. 조사 에이전트에는 제공하지 않는다."""
    with LOCK:
        if not approved or not order_id.strip() or reason not in {"normal", "wrong", "duplicate", "error"}:
            return {"accepted": False}
        result = refund_rules(order_id, reason)
        if not result["accepted"]:
            return result
        ORDERS[result["order_id"]]["status"] = "refunded"
        REQUESTS.append(("refund", result["order_id"]))
        return {"accepted": True, "status": "refunded_mock"}


def game_info(game):
    name = "".join(game.lower().split())
    for title, aliases in DB["games"].items():
        if name in {"".join(x.lower().split()) for x in [title, *aliases]}:
            return {"name": title, "premium": True}
    if name in [x.lower() for x in DB["ordinary"]]:
        return {"name": game, "premium": False}
    return dict(UNAVAILABLE)


@mcp.tool
def check_premium_game(game: str) -> dict:
    """게임명 또는 등록된 별명으로 매장의 유료 서비스 적용 여부를 조회한다."""
    return game_info(game)


@mcp.tool
def get_running_game() -> dict:
    """현재 자리의 실행 상태만 확인한다. 이 도구는 과거 차감 원인을 알려주지 않는다."""
    # 과제 시연 중 같은 프로세스에서도 실행 게임 한 항목을 변경해 비교할 수 있다.
    live = json.loads(config.STORE_FILE.read_text(encoding="utf8"))
    if live["session"] != SESSION:
        return dict(UNAVAILABLE)
    game = live["seats"][SESSION["seat"]]["game"]
    if game is None:
        return {"premium": False, "name": None}
    return game_info(game)


@mcp.tool
def get_seat_status() -> dict:
    """현재 접속 좌석의 이용 가능 상태만 반환한다."""
    seat = SESSION["seat"]
    return {"available": seat not in BLOCKED and DB["seats"][seat]["available"] is True}


@mcp.tool
def report_seat_fault() -> dict:
    """현재 좌석 장애 신고를 기록하고 관리자 확인 전까지 사용을 제한하는 모사."""
    with LOCK:
        BLOCKED.add(SESSION["seat"])
        return {"status": "blocked_mock", "available": False}


def fault_rules():
    """이전 좌석의 실제 이용 구간과 확인된 장애가 겹치는 분만 계산한다."""
    prev = SESSION.get("previous")
    if not prev or prev.get("customer") != SESSION_CUSTOMER or prev["seat"] == SESSION["seat"]:
        return dict(UNAVAILABLE)
    overlaps = []
    try:
        for f in DB["faults"]:
            if f["seat"] != prev["seat"] or f["confirmed"] is not True:
                continue
            start = max(datetime.fromisoformat(x["start"]) for x in (prev, f))
            end = min(datetime.fromisoformat(x["end"]) for x in (prev, f))
            minutes = int((end - start).total_seconds() // 60)
            if minutes > 0:
                overlaps.append((f["id"], minutes))
    except (ValueError, KeyError, TypeError):
        return dict(UNAVAILABLE)
    if len(overlaps) != 1:
        return dict(UNAVAILABLE)
    key, minutes = overlaps[0]
    if ("reward", key) in REQUESTS:
        return {"error": "already"}
    return {"fault_id": key, "minutes": minutes}


@mcp.tool
def get_fault_history() -> dict:
    """현재 고객의 이전 좌석에서 보상 가능한 장애 한 건을 확인한다."""
    return fault_rules()


@mcp.tool
def compensate_time(fault_id: str, minutes: int, approved: bool = False) -> dict:
    """동의 후 서버가 재계산한 분만 1회 적립한다. 잔여시간 원장은 가상이다."""
    with LOCK:
        if not approved or fault_rules() != {"fault_id": fault_id, "minutes": minutes}:
            return {"accepted": False}
        REQUESTS.append(("reward", fault_id))
        DB["credited_minutes"] = DB.get("credited_minutes", 0) + minutes
        return {"accepted": True, "status": "compensated_mock", "minutes": minutes}


if __name__ == "__main__":
    mcp.run(show_banner=False)
