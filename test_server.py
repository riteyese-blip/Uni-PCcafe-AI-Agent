"""원본처럼 실제 MCPAdapter와 별도 서버를 사용한다. API 키는 필요 없다."""

import asyncio
from pathlib import Path
from langchain.mcp import MCPAdapter
from mcp_io import unpack
import config


async def main():
    async with MCPAdapter(Path(__file__).parent / "mcp_server.py") as adapter:
        tools = {t.name: t for t in await adapter.list_tools()}
        assert set(tools) == config.READ_TOOLS | config.WRITE_TOOLS

        async def call(name, **kw):
            return unpack(await tools[name].ainvoke(kw))

        for short, title in [
            ("롤", "리그 오브 레전드"),
            ("메이플", "메이플스토리"),
            ("옵치", "오버워치"),
            ("배그", "배틀그라운드"),
            ("발로", "발로란트"),
        ]:
            assert (await call("check_premium_game", game=short)) == {"name": title, "premium": True}
        assert "error" in await call("check_premium_game", game="미등록게임")
        assert not (await call("check_premium_game", game="유튜브"))["premium"]
        assert "premium" in await call("get_running_game")
        assert await call("get_payment_status", order_id="T9999") == await call(
            "get_payment_status", order_id="T2001"
        )
        for oid in ["T1002", "T1006", "T1007", "T9999", "T2001"]:
            assert not (await call("check_refund_eligibility", order_id=oid))["accepted"]
        for oid, kind in [
            ("T1001", "normal"),
            ("T1003", "wrong"),
            ("T1004", "duplicate"),
            ("T1005", "error"),
        ]:
            args = {"order_id": oid, "reason": kind}
            assert (await call("check_refund_eligibility", **args))["accepted"]
            assert not (await call("request_refund", **args))["accepted"]
            assert (await call("request_refund", **args, approved=True))["accepted"]
            assert (await call("get_payment_status", order_id=oid))["status"] == "refunded"
            assert not (await call("request_refund", **args, approved=True))["accepted"]
        assert (await call("get_payment_status", order_id="T1002"))["status"] == "paid"
        info = await call("get_fault_history")
        assert info == {"minutes": 13, "fault_id": "F1"}
        assert not (await call("compensate_time", **info))["accepted"]
        assert not (await call("compensate_time", minutes=14, fault_id="F1", approved=True))["accepted"]
        assert (await call("compensate_time", **info, approved=True))["accepted"]
        assert not (await call("compensate_time", **info, approved=True))["accepted"]
        assert (await call("get_seat_status"))["available"]
        assert not (await call("report_seat_fault"))["available"]
        assert not (await call("get_seat_status"))["available"]
        print("PASS 실제 MCP 9개 도구, 별칭 5개, 거래 및 보상 재검사, 좌석 차단")
    import mcp_server as server

    server.SESSION["previous"]["customer"] = "other"
    assert "error" in server.fault_rules()
    server.ORDERS["T1001"]["used"] = False
    assert not server.refund_rules("T1001", "normal")["accepted"]
    print("PASS 별도 함수 시험, 이용자 불일치 및 잘못된 분 자료형")


if __name__ == "__main__":
    asyncio.run(main())
