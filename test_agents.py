"""모델 출력·임베딩을 모의로 대체해 온라인용 에이전트와 실제 MCP의 연결만 시험한다."""

import asyncio
from unittest.mock import patch
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatResult, ChatGeneration
from langchain_core.runnables import RunnableLambda
from langchain_core.embeddings import DeterministicFakeEmbedding
import config
import project
import rag_tools


class Scripted(BaseChatModel):
    names: tuple = ()

    @property
    def _llm_type(self):
        return "uni-test"

    def with_structured_output(self, schema, **kwargs):
        return RunnableLambda(
            lambda _: schema(
                emotion="불안",
                uncertain=False,
                evidence="불안",
                intensity=2,
                verbal_abuse=False,
                handoff=False,
                intent="usage",
            )
        )

    def bind_tools(self, tools, **kwargs):
        return self.model_copy(update={"names": tuple(t.name for t in tools)})

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if not self.names or any(isinstance(x, ToolMessage) for x in messages):
            msg = AIMessage(content="A")
        else:
            calls = []
            for name in self.names:
                args = (
                    {"keywords": "유료게임 추가 차감"}
                    if name == "retrieve"
                    else {}
                    if name == "inspect_session"
                    else {"request": "유료게임 추가 차감"}
                )
                calls.append({"name": name, "args": args, "id": name})
            msg = AIMessage(content="", tool_calls=calls)
        return ChatResult(generations=[ChatGeneration(message=msg)])


async def main():
    log = project.Log()
    with (
        patch.object(project, "api_key", return_value=None),
        patch.object(rag_tools, "api_key", return_value=None),
        patch("langchain_google_genai.ChatGoogleGenerativeAI", return_value=Scripted()),
        patch(
            "langchain_google_genai.GoogleGenerativeAIEmbeddings",
            return_value=DeterministicFakeEmbedding(size=48),
        ),
    ):
        async with project.create_runtime(log, offline=False) as graph:
            state = await graph.ainvoke({"message": config.CASES["anxious"]}, project.make_cfg("test"))
            calls = {e["name"] for e in log.events if e["event"] == "tool_start"}
            assert {
                "ask_system_agent",
                "ask_policy_agent",
                "retrieve",
                "inspect_session",
                "search_policy",
                "get_running_game",
            } <= calls, calls
            assert state["status"] == "answered" and "걱정" in state["reply"], state
            assert any("§3.2" in source for source in state["sources"])
            print("PASS 모의 분석·감독·문서·시스템·작성, 실제 PDF/벡터 저장소/MCP. Gemini 품질 시험 아님.")
    rag_tools.build_store.cache_clear()


if __name__ == "__main__":
    asyncio.run(main())
