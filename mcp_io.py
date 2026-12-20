"""원본 test_server.unpack을 서버 시험과 프로젝트가 함께 사용한다."""

import json


def unpack(result):
    if isinstance(result, dict):
        return result
    if isinstance(result, str):
        return json.loads(result)
    for block in result:
        if isinstance(block, dict) and block.get("type") == "text":
            return json.loads(block["text"])
    raise ValueError("서버 반환 형식을 확인하세요.")
