"""학생 수정 ②: 유니의 조항 단위 검색. 8장과 동일한 벡터 저장소."""

from functools import lru_cache
from pathlib import Path
import re

from dotenv import load_dotenv
from langchain.tools import tool
from langchain_community.document_loaders import PyMuPDFLoader, TextLoader
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_core.documents import Document
import os

import config


def split_articles(docs):
    """조항 번호(1.1 등)부터 다음 조항 전까지 보존. 페이지 경계도 이어 붙임."""
    text = ""
    spans = []
    for d in docs:
        start = len(text)
        text += d.page_content + "\n"
        spans.append((start, len(text), d.metadata))
    starts = list(re.finditer(r"(?m)^\s*(\d+\.\d+)\s+", text))
    if not starts:
        raise ValueError("조항 번호를 찾지 못함. '1.1 조항 이름: 내용' 형식으로 문서를 작성하세요.")
    result = []
    for i, m in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
        content = text[m.start() : end].strip()
        # 다음 장 제목은 조항 내용이 아니므로 제거
        content = re.split(r"(?m)^제\d+장\s", content)[0].strip()
        meta = next(dict(md) for a, b, md in spans if a <= m.start() < b)
        meta["article"] = m.group(1)
        result.append(Document(page_content=content, metadata=meta))
    return result


@lru_cache(maxsize=1)
def articles():
    path = str(config.DOC_FILE)
    docs = (
        PyMuPDFLoader(path).load()
        if Path(path).suffix.lower() == ".pdf"
        else TextLoader(path, encoding="utf-8").load()
    )
    if not docs or not any(d.page_content.strip() for d in docs):
        raise ValueError("문서 내용이 비어 있음. PDF 페이지 수·텍스트를 확인하세요.")
    chunks = split_articles(docs)
    if len({d.metadata["article"] for d in chunks}) != len(chunks):
        raise ValueError("중복 조항 번호")
    return chunks


def api_key():
    """강의 예제 키 이름을 그대로 지원한다. 키를 콘솔에 출력하지 않는다."""
    load_dotenv(config.ROOT / ".env")
    key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
    if not key or key.lower().startswith(("your_", "여기에", "입력")):
        raise ValueError(
            ".env.example을 복사하여 .env의 GEMINI_API_KEY를 설정하거나 --offline으로 시험하세요."
        )
    return key


@lru_cache(maxsize=1)
def build_store():
    from langchain_google_genai import GoogleGenerativeAIEmbeddings

    key = api_key()
    embedding = GoogleGenerativeAIEmbeddings(
        model=os.getenv("UNI_EMBED_MODEL", config.EMBED_MODEL), google_api_key=key
    )
    return InMemoryVectorStore.from_documents(articles(), embedding=embedding)


def lexical(query):
    """키 없는 시험에 한해서만 문자 2그램 유사도 검색을 쓴다."""

    def pairs(s):
        s = re.sub(r"\s+", "", s.lower())
        return set(zip(s, s[1:]))

    q = pairs(query)

    def score(d):
        words = pairs(d.page_content)
        return len(q & words) / max(1, len(q | words))

    return sorted((d for d in articles() if score(d)), key=score, reverse=True)[: config.TOP_K]


@tool
def search_policy(query: str, required: str = "", offline: bool = False) -> str:
    """유년식 PC방 규정을 검색한다. 필수 조항은 누락 방지를 위해 번호로도 대조한다."""
    found = lexical(query) if offline else build_store().similarity_search(query, k=config.TOP_K)
    # 의미 검색 결과에 업무상 필요한 조항을 보충하되 없는 번호를 만들어내지 않는다.
    unique = {d.metadata["article"]: d for d in found}
    for d in articles():
        if d.metadata["article"] in required.split():
            unique.setdefault(d.metadata["article"], d)
    parts = []
    for number, doc in unique.items():
        page = doc.metadata.get("page")
        heading, body = doc.page_content.split("\n", 1)
        rest = body if heading.strip() == number else doc.page_content[len(number) :]
        title, _, text = rest.strip().partition("\n")
        parts.append(
            {
                "title": title,
                "body": " ".join(text.split()),
                "article": number,
                "source": Path(doc.metadata["source"]).name,
                "page": page + 1 if page is not None else None,
                "content": " ".join(rest.split()),
                "ranked": doc in found,
            }
        )
    import json

    return json.dumps(parts, ensure_ascii=False)
