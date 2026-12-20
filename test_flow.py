"""키 없이 실제 MCP, PDF, LangGraph를 한 흐름으로 검증한다. 원본 데이터는 바꾸지 않는다."""

import asyncio
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from langgraph.types import Command
import config
from project import Log, create_runtime, make_cfg
from rag_tools import articles


async def exercise(path):
    chunks = articles()
    assert len(chunks) == 36 and len({d.metadata["article"] for d in chunks}) == 36
    assert next(d for d in chunks if d.metadata["article"] == "3.1").metadata["page"] == 1
    log = Log()
    tests = 0
    async with create_runtime(log, offline=True) as graph:

        async def turn(message, expected, has="", thread="", decision=None):
            nonlocal tests
            cfg = make_cfg(thread or str(tests))
            a = await graph.ainvoke({"message": message}, cfg)
            if decision:
                assert "__interrupt__" in a, (message, a)
                a = await graph.ainvoke(Command(resume=decision), cfg)
            assert a["status"] == expected and has in a["reply"], (message, a["status"], a["reply"])
            tests += 1
            print(f"{tests:02d}", a["intent"], a["emotion"], a["status"], a["reply"][:68])
            return a

        cases = config.CASES
        base = await turn(cases["neutral"], "answered", "리그 오브 레전드")
        anx = await turn(cases["anxious"], "answered", "걱정")
        angry = await turn(cases["angry"], "answered", "불편")
        assert base["facts"] == anx["facts"] == angry["facts"]
        assert len({r["reply"] for r in (base, anx, angry)}) == 3
        assert any("§3.2" in x for x in base["sources"])
        db = json.loads(path.read_text(encoding="utf8"))
        db["seats"]["45"]["game"] = None
        path.write_text(json.dumps(db, ensure_ascii=False), encoding="utf8")
        no_game = await turn(cases["neutral"], "answered", "현재 실행 중인 유료게임이 없어")
        assert no_game["facts"] != base["facts"]
        await turn(cases["alias"], "answered", "발로란트")
        await turn("옵치도 유료인가요?", "answered", "오버워치")
        await turn("메이플은요?", "answered", "메이플스토리")
        await turn(cases["estimate"], "answered", "90분")
        await turn("두 시간 남았는데 유료게임 하면 몇 시까지 쓸 수 있죠?", "answered", "90분")
        await turn("롤도 유료게임인가요?", "answered", "리그 오브 레전드", thread="chat")
        await turn("그럼 켜놓고 유튜브만 봐도요?", "answered", "최소화", thread="chat")
        await turn("유료게임 두 개를 같이 실행하면?", "answered", "동시에")
        await turn(cases["policy"], "answered", "계속")
        await turn("회원가입 혜택은 뭐야?", "answered", "카카오페이")
        await turn("5천원 충전하면 회원은 몇 시간인가요?", "answered", "6시간")
        await turn("로그아웃하면 시간이 사라져요?", "answered", "소멸")
        await turn("자리 이동 어떻게 하나요?", "answered", "로그아웃")
        await turn("동시 로그인 되나요?", "answered", "여러 좌석")
        await turn("회원이 로그아웃하면 시간이 사라지나요?", "answered", "보존", thread="history")
        await turn("그럼 비회원은요?", "answered", "계속", thread="history")
        await turn("비밀번호가 기억이 안 나요", "handoff_mock", "본인 확인")
        await turn("개인별 차감 이력 보여줘", "answered", "제공하지")
        await turn(cases["unknown"], "answered", "확인하기 어려워")
        await turn(cases["handoff"], "handoff_mock")
        await turn("아 씨, 왜 시간이 빨리 줄어요?", "answered", "차감")
        await turn("유니 너 바보야", "answered", "자제", thread="abuse")
        await turn("유니 너 바보야", "handoff_mock", "폭언", thread="abuse")
        clean = await turn("회원 가입 혜택은?", "answered", thread="new")
        assert clean["warnings"] == 0
        await turn("환불 가능한가요?", "answered", "아직 처리하지")
        await turn("T1003 환불 가능해요?", "answered", "T1003", thread="follow")
        await turn("그럼 환불해 주세요", "rejected_mock", thread="follow", decision="reject")
        await turn("옵치 하면 얼마나 쓸 수 있나요?", "answered", "숫자", thread="time")
        await turn("120분", "answered", "90분", thread="time")
        await turn(cases["refund"], "rejected_mock", decision="reject")
        await turn(cases["refund"], "refunded_mock", decision="approve")
        await turn(cases["refund"], "handoff_mock", "이미 환불")
        for name in ["used", "missing"]:
            await turn(cases[name], "handoff_mock")
        for name in ["wrong", "duplicate", "error"]:
            await turn(cases[name], "refunded_mock", decision="approve")
        await turn("유료게임 차감 환불해 주세요", "handoff_mock")
        await turn("이전 자리 장애 보상해 주세요. 진짜 짜증 나요.", "handoff_mock", "추가 검토")
        await turn(cases["extra"], "handoff_mock")
        await turn(cases["reward"], "handoff_mock", "보류", decision="review")
        await turn(cases["reward"], "rejected_mock", decision="reject")
        await turn(cases["reward"], "compensated_mock", "13분", decision="approve")
        await turn(cases["reward"], "handoff_mock", "이미 보상")
        await turn(cases["fault"], "handoff_mock", "점검 대기")
        await turn("자리 이동하고 싶어요", "handoff_mock", "점검")
        events = log.events
        calls = [e["name"] for e in events if e["event"] == "tool_start"]
        assert "search_policy" in calls and "get_running_game" in calls
        assert calls.count("request_refund") == 4 and calls.count("compensate_time") == 1
        assert not any(e["event"] == "research_error" for e in events)
        print(f"PASS {tests}건: PDF 36개 조항, 실제 MCP, LangGraph. 규칙 시험 모드.")


async def main():
    # 실제 자식 서버는 임시 사본의 config와 데이터를 읽는다.
    with TemporaryDirectory(dir=config.ROOT.parent) as temp:
        sandbox = Path(temp)
        (sandbox / "data").mkdir()
        for f in ("mcp_server.py", "config.py", "data/store.json"):
            shutil.copyfile(config.ROOT / f, sandbox / f)
        root = config.ROOT
        try:
            config.ROOT = sandbox
            await exercise(sandbox / "data/store.json")
        finally:
            config.ROOT = root


if __name__ == "__main__":
    asyncio.run(main())
