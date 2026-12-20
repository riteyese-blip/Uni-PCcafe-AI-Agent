"""학생 수정 ① 유년식 PC방의 역할, 문서, 응대 지침과 시험 입력."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent
SERVICE = "유년식 PC방 AI 상담원 유니"
GREETING = (
    f"안녕하세요! {SERVICE}입니다.\n"
    "이용시간, 유료게임, 회원 혜택, 결제와 환불을 안내해 드려요.\n"
    "PC 장애가 발생하면 직원 연결도 도와드릴게요. 궁금하신 내용을 입력해 주세요."
)
MODEL = "gemini-3.8-flash"  # 수업 기본값, 계정에 따라 .env에서 변경 가능
EMBED_MODEL = "gemini-embedding-001"
DOC_FILE = ROOT / "data/uni_policy.pdf"
STORE_FILE = ROOT / "data/store.json"
TOP_K = 3
GRAPH_LIMIT = 20
AGENT_LIMIT = 12

POLICY_ROLE = "유년식 PC방 운영 규정에서 문의와 관련된 조항과 출처를 찾는 문서 담당"
SYSTEM_ROLE = "현재 가상 세션의 게임, 좌석, 결제와 장애 기록을 조회하는 시스템 담당"
POLICY_WHEN = "규정 근거가 필요하면 문서 담당에게 해당 주제의 검색을 맡깁니다."
SYSTEM_WHEN = "게임 적용 여부, 실행 상태, 장애 또는 결제 확인은 시스템 담당에게 맡깁니다."
HANDOFF_RULE = (
    "직원 연결 요청, 현재 PC 장애, 계정 찾기, 추가 보상 요구는 직원 확인 대상. "
    "일반적인 감정 표현만으로 이관하지 말 것."
)
EMOTIONS = ["중립", "분노", "불안", "당황", "실망", "만족"]
STYLE_RULES = {
    "중립": "확인된 사실과 다음 절차를 간결히 안내한다.",
    "분노": "불편을 인정하고 확인되지 않은 원인을 단정하지 않는다.",
    "불안": "걱정을 인정하고 확인 순서를 차분하게 알린다.",
    "당황": "당장 할 수 있는 조치를 쉽게 설명한다.",
    "실망": "기대에 못 미친 점에 공감하고 대안을 안내한다.",
    "만족": "짧게 감사하고 마무리한다.",
}
UNCERTAIN_STYLE = "감정을 추측하지 말고 꼭 필요한 사항만 확인한다."
WRITER_RULES = [
    "친절한 존댓말을 쓰고 결제·장애 문제에서는 정중하게 응대한다.",
    "고객의 감정에 따라 규정, 권한, 금액과 시간을 바꾸지 않는다.",
    "도입 문구만 고른다. 사실과 출처, 처리 결과는 프로그램이 붙인다.",
]
READ_TOOLS = {
    "get_running_game",
    "check_premium_game",
    "get_seat_status",
    "get_fault_history",
    "get_payment_status",
    "check_refund_eligibility",
}
WRITE_TOOLS = {"request_refund", "compensate_time", "report_seat_fault"}


def validate_settings():
    """감정을 추가할 때 응대 정책이 빠지지 않도록 검증한다."""
    if not EMOTIONS or len(set(EMOTIONS)) != len(EMOTIONS):
        raise ValueError("감정 목록 중복 또는 누락")
    if set(EMOTIONS) != set(STYLE_RULES) or not all(v.strip() for v in STYLE_RULES.values()):
        raise ValueError("감정 목록과 응대 지침을 확인하세요.")
    if READ_TOOLS & WRITE_TOOLS:
        raise ValueError("조회와 처리 권한이 중복되었습니다.")


validate_settings()
BASE = "왜 이용시간이 빨리 줄어들어요?"
CASES = {
    "neutral": BASE,
    "anxious": BASE + " 너무 불안해요.",
    "angry": BASE + " 짜증 나요.",
    "policy": "비회원도 남은 시간을 다음에 쓸 수 있나요?",
    "alias": "발로도 시간이 더 차감되나요?",
    "estimate": "2시간 남았는데 롤 하면 몇 시까지 쓸 수 있나요?",
    "refund": "방금 충전한 건 환불해 주세요.",
    "used": "T1002 환불해 주세요.",
    "wrong": "다른 계정에 잘못 충전한 T1003 환불해 주세요.",
    "duplicate": "중복 결제된 T1004 환불해 주세요.",
    "error": "결제 오류 T1005 환불해 주세요.",
    "fault": "지금 이 자리 마우스가 고장 났어요.",
    "handoff": "직원 연결해 주세요.",
    "reward": "자리를 옮겼어요. 이전 자리에서 멈춘 시간 보상해 주세요.",
    "extra": "이전 자리 장애 보상 시간을 더 주세요.",
    "missing": "T9999 환불해 주세요.",
    "unknown": "라면 주문 언제 나와요?",
}
