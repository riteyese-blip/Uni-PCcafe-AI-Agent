"""실제 LangGraph에 모의 응답을 주입하여 경로와 전달 상태 시험. 키 불필요."""

import asyncio
from types import SimpleNamespace
from langchain_core.runnables import RunnableLambda
from langgraph.types import Command
from project import build_graph, Log, make_cfg
import config


async def main():
    tests = 0
    for emotion, uncertain in [("중립", False), ("불안", False), ("분노", True)]:
        for decision in ["approve", "reject"]:
            captured = []
            invoked = []

            def analyze(message):
                return SimpleNamespace(
                    emotion=emotion,
                    uncertain=uncertain,
                    evidence="모의 단서",
                    handoff=False,
                    intensity=2,
                    verbal_abuse=False,
                    intent="refund",
                )

            async def research(_):
                return {
                    "facts": "모의 규정과 미사용 확인",
                    "action": {"tool": "request_refund", "args": {}},
                    "sources": ["모의 문서"],
                    "handoff": False,
                }

            async def writer(prompt):
                captured.append(prompt)
                return "A"

            async def execute(name, params):
                invoked.append(name)
                assert params == {"approved": True}
                return {"accepted": True, "status": "refunded_mock"}

            graph = build_graph(RunnableLambda(analyze), research, writer, Log(), execute)
            cfg = make_cfg(f"{emotion}-{decision}")
            out = await graph.ainvoke({"message": "환불해 주세요. 모의 단서"}, cfg)
            assert "__interrupt__" in out and not invoked
            style = config.UNCERTAIN_STYLE if uncertain else config.STYLE_RULES[emotion]
            assert out["style"] == style and out["uncertain"] is uncertain
            assert style in captured[0] and out["facts"] in captured[0]
            end = await graph.ainvoke(Command(resume=decision), cfg)
            assert end["status"] == ("refunded_mock" if decision == "approve" else "rejected_mock")
            assert len(invoked) == int(decision == "approve")
            tests += 1

    async def forbidden(_):
        raise AssertionError("즉시 이관에서는 조사·작성 금지")

    import counsel

    graph = build_graph(RunnableLambda(counsel.detect), forbidden, forbidden, Log())
    out = await graph.ainvoke({"message": "직원 연결해 주세요"}, make_cfg("handoff"))
    assert out["status"] == "handoff_mock"
    print(f"PASS {tests + 1}건: 실제 그래프의 모의 상태 전달·승인·거절·이관. 실제 API 검증 아님.")


if __name__ == "__main__":
    asyncio.run(main())
