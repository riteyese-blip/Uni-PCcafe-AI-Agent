"""유니가 다루는 업무와 판정 규칙. 모델의 문장만으로 결제나 보상을 처리하지 않는다."""

import json
import re
from datetime import datetime, timedelta
from types import SimpleNamespace
import config

GAMES = json.loads(config.STORE_FILE.read_text(encoding="utf8"))
ALIASES = {s.lower(): k for k, names in GAMES["games"].items() for s in [k, *names]}
ALIASES.update({s: s for s in GAMES["ordinary"]})
INTENTS = {
    "fee": "요금표",
    "member": "회원 혜택",
    "expiry": "잔여시간 보존",
    "move": "좌석 이동",
    "login": "중복 로그인",
    "account": "계정 찾기",
    "game": "유료게임 종류",
    "usage": "추가 차감",
    "estimate": "예상 종료 시각",
    "second": "중복 게임 실행",
    "refund": "환불",
    "reward": "이전 좌석 장애 보상",
    "fault": "현재 PC 장애",
    "extra": "추가 보상",
    "staff": "직원 연결",
    "private": "비공개 정보",
    "unknown": "문서 범위 밖",
    "thanks": "감사 인사",
}
ARTICLES = {
    "fee": "2.1",
    "member": "1.1 1.2",
    "expiry": "1.2 1.3",
    "move": "7.1 7.3",
    "login": "7.2",
    "account": "4.1",
    "game": "3.1 3.2",
    "usage": "3.2 3.3 3.6",
    "estimate": "3.2 3.5",
    "second": "3.4",
    "refund": "5.1 5.4 5.5",
    "reward": "6.2 6.3",
    "fault": "6.1",
    "extra": "6.4",
    "staff": "8.5",
    "private": "3.6 4.2",
    "unknown": "",
    "thanks": "8.2",
}
CUES = {
    "분노": r"짜증|화가\s*나|화나요|열받|빡치|빡쳐|분통|화납니다",
    "불안": r"불안|걱정|초조|무서워",
    "당황": r"당황|어떡|당혹|어\?",
    "실망": r"실망|속상|별로네요|아쉽|허탈",
    "만족": r"고마|감사|해결됐|만족해",
}
WARNING = "직접적인 모욕 표현은 자제해 주세요. "
OPENERS = {
    "중립": ("", ""),
    "분노": ("불편하셨겠어요. ", "이용에 불편을 겪으셨군요. 확인된 내용부터 안내드릴게요. "),
    "불안": ("걱정되실 수 있어요. ", "많이 걱정되시겠어요. 확인할 내용을 차례로 안내드릴게요. "),
    "당황": ("당황스러우셨겠어요. ", "많이 당황하셨겠어요. 먼저 확인할 부분부터 안내드릴게요. "),
    "실망": ("기대에 못 미쳐 아쉬우셨겠어요. ", "많이 속상하셨겠어요. 가능한 방법을 안내드릴게요. "),
    "만족": ("도움이 되었다니 다행이에요. ", "해결되었다니 정말 다행입니다. "),
}


def detect(message):
    """키 없는 경로 시험용 감정 분석기. 추정 모형과 구분한다."""
    neg = re.search(r"불안하지\s*않|화나지\s*않|걱정\s*없|짜증\s*안|안\s*불안", message)
    hits = [(k, m.group()) for k, p in CUES.items() if (m := re.search(p, message))]
    bad = bool(
        re.search(r"(?:너|니가|유니|직원|야|상담원).{0,10}(?:병신|바보|멍청|새끼|꺼져|[xX]{2})", message)
    )
    strong = re.search(r"진짜|정말|너무|미치|도저히|엄청|화가 많이|!!", message)
    return SimpleNamespace(
        emotion=hits[0][0] if hits else "중립",
        evidence=hits[0][1] if hits else "",
        uncertain=bool(neg or len(hits) > 1),
        intensity=3 if bad or (hits and strong) else 2 if hits else 1,
        verbal_abuse=bad,
        intent="unknown",
        handoff=False,
    )


def game_name(msg):
    for word in sorted(ALIASES, key=len, reverse=True):
        if re.search(
            r"(?<![가-힣a-z])"
            + re.escape(word)
            + r"(?=$|[\s?!.]|도|는|은|이|가|을|를|하|켜|랑|과|만|에|하면)",
            msg.lower(),
        ):
            return ALIASES[word]
    return ""


def classify(msg, previous="", suggested="unknown"):
    """직접 이관 및 처리 조건은 코드로 우선 검사한다."""
    q = re.sub(r"\s+", "", msg)

    def has(pattern):
        return bool(re.search(pattern, q, re.I))

    if has("직원.*(연결|불러|호출|바꿔)|사람과|상담원연결|담당자연결"):
        return "staff"
    if has("비밀번호|비번|아이디|계정찾|계정분실|로그인정보"):
        return "account"
    if has(
        "정산|(?<!회)원가|실제단가|내부단가|유료게임.*(정확한비용|원단위|단가)|세부차감|차감(이력|내역)|개인정보|결제(기록|내역)|다른사람.*정보|내잔여시간|잔여시간얼마|몇분남았"
    ):
        return "private"
    if has("추가.*보상|보상.*더|더.*보상|보상.*추가|더주세요|더줘|보상.*부족") and (
        "보상" in q or previous == "reward"
    ):
        return "extra"
    past = has("이전|옮겼|옮긴|옮기기전|아까|전자리|이동후|전에쓰던|지난좌석")
    if past and has("장애|멈|고장|보상|먹통|끊|돌려|복구|튕"):
        return "reward"
    if has("중복로그인|동시로그인|동시에.*로그인|여러.*로그인|다른좌석.*로그인중"):
        return "login"
    if has(
        "동시실행|두개.*게임|게임.*두개|다른게임.*(차단|안켜|안열|실행|안돼|안되)|두번째게임|게임.*동시에|같이실행"
    ):
        return "second"
    if has("켜놓|켜고|실행중") and has("차단|안켜|안돼|안되") and game_name(msg):
        return "second"
    if (
        has(
            "고장|먹통|장애|멈췄|멈춰|튕|꺼져버|안켜|소리가안|안들려|끊겨|렉걸|안움직|안먹|작동.*않|실행.*않"
        )
        or (
            has("마우스|키보드|컴퓨터|pc|헤드셋|이어폰|인터넷|게임|모니터|마이크|스피커|화면")
            and has("안돼|안되|안나와|안됨")
        )
    ) and not has("환불|결제|충전|비회원|좌석이동|중복로그인"):
        return "fault"
    if has("보상"):
        return "reward"
    if has("결제.*(안돼|안되|안됐)|카드.*(두번|중복)"):
        return "staff"
    if has("환불|결제오류|이중결제|중복결제|결제.*두번|두번.*결제|잘못충전|결제취소|다른계정.*충전"):
        return "refund"
    if previous == "refund" and has("^(그럼|그거|네|예|진행|해줘|해주세요)"):
        return "refund"
    if previous == "estimate" and has(r"\d+(시간|분)"):
        return "estimate"
    if has("좌석이동|자리.*(이동|바꾸|옮)|다른자리"):
        return "move"
    if has(
        "유효|보존|소멸|다음|로그아웃|꺼도|꺼지|끄면|종료(?!시각)|사라|이월|재방문|비회원.*남은시간"
    ) and not has("유료|게임|몇시|예상"):
        return "expiry"
    if previous in {"expiry", "move", "fee"} and has("^(그럼)?(비회원|회원)(은|도|이요|요|\\?)"):
        return previous
    if has("요금표|요금제|충전.*(얼마|시간)|회원.*(차이|요금|금액)|[0-9]원|만원|천원|얼마에"):
        return "fee"
    if has("몇시|얼마나.*(가능|할수|쓸수|써요|해요)|종료시각|예상시간|얼마동안|언제까지"):
        return "estimate"
    if has("가입|회원혜택|간편결제|카카오페이|회원.*장점"):
        return "member"
    if has(
        "켜놓|켜두|최소화|켜놓고|백그라운드|줄어|빨리|왜.*차감|시간.*빠르|유튜브만|게임.*차감률|게임.*차감비율"
    ):
        return "usage"
    if game_name(msg) or has("게임.*(해당|대상|종류)|유료인가|유료야|유료게임인가"):
        return "game"
    if has("유료게임|차감"):
        return "usage"
    if has("감사|고마|해결됐"):
        return "thanks"
    if previous in INTENTS and has("^(그럼|그러면|그건|그거|그때|그렇게|그게|다시설명|얼마나|언제까지)"):
        return previous
    # 모델의 오분류만으로 좌석 차단이나 금전 처리를 개시하지 않는다.
    if suggested in {
        "fee",
        "member",
        "expiry",
        "move",
        "login",
        "game",
        "usage",
        "estimate",
        "second",
        "private",
        "staff",
        "account",
        "thanks",
    }:
        return suggested
    return "unknown"


def plan(message, intent, previous_game="", previous_order=""):
    q = re.sub(r"\s+", "", message)
    name = game_name(message)
    if not name and (re.search("그럼|그러면|그게임|그거", q) or intent == "estimate"):
        name = previous_game
    ids = list(dict.fromkeys(re.findall(r"(?<![A-Z0-9])T\d+(?![0-9])", message.upper())))
    order = ids[0] if len(ids) == 1 else ""
    if not ids and intent == "refund" and not re.search("최근|방금|새로|마지막", q):
        order = previous_order
    reason = (
        "wrong"
        if re.search("잘못|다른계정|남의계정", q)
        else "duplicate"
        if re.search("중복|두번|이중", q)
        else "error"
        if "오류" in q
        else "any"
    )
    refs = ARTICLES[intent].split()
    calls = {}
    reason_bad = ""
    if intent == "fee":
        refs = [f"2.{i}" for i in range(2, 8)]
    elif intent == "refund":
        refs += ["5.2", "5.3"]
        if len(ids) > 1 or (not ids and re.search(r"[A-Za-z]\d{3,}|\d{4,}번", message)):
            reason_bad = "거래를 한 건으로 확인할 수 없어요."
        elif re.search("유료게임|정상차감|추가차감|차감.*환불", q):
            reason_bad = "정상적인 유료게임 차감에 대한 환불은 직원 확인이 필요합니다."
        else:
            calls = {
                "get_payment_status": {"order_id": order},
                "check_refund_eligibility": {"order_id": order, "reason": reason},
            }
    elif intent == "reward":
        calls = {"get_fault_history": {}}
    elif intent in {"usage", "second", "estimate"}:
        calls = {"get_running_game": {}}
        if name:
            calls["check_premium_game"] = {"game": name}
    elif intent == "game" and name:
        calls = {"check_premium_game": {"game": name}}
    elif intent == "move":
        calls = {"get_seat_status": {}}
    return dict(intent=intent, refs=refs, calls=calls, name=name, order=order, problem=reason_bad)


def estimate(msg, premium):
    for word, value in (("한시간", "1시간"), ("두시간", "2시간"), ("세시간", "3시간")):
        msg = msg.replace(word, value)
    hr = re.search(r"(\d+)\s*시간", msg)
    minute = re.search(r"(\d+)\s*분", msg)
    remaining = (int(hr[1]) * 60 if hr else 0) + (int(minute[1]) if minute else 0)
    if not 0 < remaining <= 60000:
        return "남은 시간을 숫자로 알려 주세요. 예를 들어 ‘120분 남았는데 롤 하면 몇 시까지 가능해요?’라고 입력해 주세요."
    length = round(remaining * 0.75) if premium else remaining
    end = datetime.now() + timedelta(minutes=length)
    label = "유료게임을 계속 실행하면" if premium else "일반 이용을 계속하면"
    return f"지금부터 {label} 약 {length}분 동안 이용할 수 있어요. 예상 종료는 {end:%m월 %d일 %H시 %M분}입니다."


def resolve(s, docs, records):
    """검색된 문서 본문과 실제 MCP 도구 반환값을 검증해 답변과 승인 대상을 구분한다."""
    p = s["plan"]
    intent = p["intent"]
    q = re.sub(r"\s+", "", s["message"])

    def review(text):
        return {"facts": text, "handoff": True, "action": {}}

    def ok(text, **action):
        return {"facts": text, "handoff": False, "action": action}

    if intent == "unknown":
        return ok(
            "해당 내용은 매장 규정에서 확인하기 어려워요. 이용시간, 회원, 좌석, 결제 또는 장애에 관해 문의해 주세요."
        )
    if not all(k in docs for k in p["refs"]):
        return review("필요한 운영 규정을 확인하지 못했습니다.")
    if p["problem"]:
        return review(p["problem"])
    if any("error" in row for row in records.values()):
        if any(row.get("error") == "already" for row in records.values()):
            return review("이미 보상이 처리된 기록이 있어요.")
        return review("대상 기록을 확인하기 어렵습니다.")
    if intent == "fee":
        prices = []
        numerals = {
            "천원": "1000",
            "삼천원": "3000",
            "오천원": "5000",
            "만원": "10000",
            "이만원": "20000",
            "오만원": "50000",
        }
        val = re.search(r"([\d,]+)(천|만)?원", q)
        amount = (
            int(val[1].replace(",", "")) * {"천": 1000, "만": 10000, None: 1}[val[2]]
            if val and val[1].replace(",", "").isdigit()
            else None
        )
        if amount is None:
            amount = next(
                (int(numerals[k]) for k in sorted(numerals, key=len, reverse=True) if k in q), None
            )
        for k in p["refs"]:
            content = docs[k]["content"]
            if amount is None or content.startswith(f"{amount:,}원 "):
                prices.append(
                    content.replace("충전 회원은", "충전 시 회원은").replace(
                        "이용할 수 있다.", "이용하실 수 있어요."
                    )
                )
        return ok("\n".join(prices) or "해당 금액은 충전 요금표에 없어요. 다른 금액을 알려 주세요.")
    if intent == "refund":
        row = records["check_refund_eligibility"]
        status = records["get_payment_status"]
        if not row.get("accepted"):
            return review(
                "이미 환불된 거래입니다."
                if row.get("reason") == "already"
                else "자동 환불 조건을 확인할 수 없어 직원 검토가 필요합니다."
            )
        if row["order_id"] != status["order_id"] or row["kind"] != status["type"]:
            return review("결제 기록이 서로 맞지 않습니다.")
        kind = row["kind"]
        label = {
            "normal": "미사용 충전",
            "wrong": "잘못 충전된 미사용 거래",
            "duplicate": "확인된 중복 결제",
            "error": "확인된 결제 오류",
        }[kind]
        ans = f"{label} 건({row['order_id']})은 환불 가능합니다."
        if re.search("하지마|안할|하지않|원하지않|취소하지|환불취소", q) or not re.search(
            "환불해|처리해|진행해|환불신청|환불요청|환불부탁|환불받고싶|환불하고싶|돌려|^네$|^예$|^해줘|^해주세요",
            q,
        ):
            return ok(
                ans + " 아직 처리하지 않았습니다. 원하시면 이 거래의 환불을 요청해 주세요.",
            )
        return ok(
            ans + " 해당 거래의 가상 환불을 승인하시겠어요?",
            tool="request_refund",
            args={"order_id": row["order_id"], "reason": kind},
        )
    if intent == "reward":
        r = records["get_fault_history"]
        if not r.get("minutes"):
            return review("장애 시간을 확인하기 어렵습니다.")
        return ok(
            f"이전 좌석에서 확인된 장애 시간은 {r['minutes']}분입니다. 같은 시간만큼 가상 보상을 승인하시겠어요?",
            tool="compensate_time",
            args={"fault_id": r["fault_id"], "minutes": r["minutes"]},
        )
    if intent == "game":
        if not p["name"]:
            return ok(
                "매장 등록 여부를 확인하려면 정확한 게임명을 알려 주세요. "
                + body_text(docs["3.1"]["body"].split("특정 게임")[0].strip())
            )
        r = records["check_premium_game"]
        return ok(
            f"{r['name']} 이용 중에는 "
            + (surcharge(docs) if r["premium"] else "유료게임 추가 차감이 적용되지 않습니다.")
        )
    if intent in {"usage", "second", "estimate"}:
        r = records["get_running_game"]
        if intent == "estimate":
            premium = records.get("check_premium_game", r)["premium"]
            if "유료게임" in q:
                premium = not bool(re.search("안하면|안하고|없이|끄면|종료하면", q))
            return ok(estimate(q, premium))
        if intent == "second":
            return ok(
                "유료게임은 동시에 두 개를 실행할 수 없어요. 먼저 실행한 게임을 완전히 종료한 뒤 다른 게임을 실행해 주세요."
                + (
                    " 현재 유료게임이 실행 중이에요."
                    if r["premium"]
                    else " 현재 실행 중인 유료게임은 확인되지 않아요."
                )
            )
        now = (
            f"현재 {r['name']} 실행 중이라 유료게임 추가 차감이 적용되고 있어요."
            if r["premium"]
            else "현재 실행 중인 유료게임이 없어 추가 차감은 적용되지 않아요. 과거 차감 원인은 현재 상태만으로 알 수 없어요."
        )
        background = body_text(docs["3.3"]["body"])
        return ok(
            now + " 유료게임은 " + surcharge(docs) + " " + surcharge(docs, example=True) + " " + background
        )
    if intent == "move" and not records["get_seat_status"]["available"]:
        return review("현재 좌석은 장애 점검 중입니다.")
    if intent == "private":
        return ok(
            "개인별 상세 기록과 내부 정산 정보는 채팅으로 제공하지 않아요. 별도 확인은 카운터에 문의해 주세요."
        )
    if intent == "thanks":
        return ok("또 궁금한 점이 있으면 말씀해 주세요.")
    # 일반 이용 규정은 검색한 조항의 본문을 직접 활용한다.
    clauses = {"member": "1.1", "expiry": "1.2", "move": "7.1", "login": "7.2"}
    article = clauses[intent]
    if "비회원" in q and intent in ("expiry", "move"):
        article = "1.3" if intent == "expiry" else "7.3"
    text = body_text(docs[article]["body"])
    if article == "7.3":
        text = "비회원은 카운터에 문의해 주세요. PC를 종료한 뒤에도 시간이 차감돼요."
    return ok(text)


def surcharge(docs, example=False):
    """비율과 예시는 PDF 제3.2항에서 읽는다. 문서 변경으로 찾지 못하면 자동 안내를 보류한다."""
    text = docs["3.2"]["body"]
    sentence = re.search(r"일반 이용보다 .*?차감된다\.", text)
    illustration = re.search(r"한 시간 실행하면 .*?줄어든다\.", text)
    if not sentence or not illustration:
        raise ValueError("3.2항 형식 확인")
    return body_text(illustration.group() if example else sentence.group())


def body_text(text):
    # PDF 각 조항의 제목과 본문은 별도 필드로 검색한 뒤 전달한다.
    return (
        text.replace("차감된다.", "차감됩니다.")
        .replace("적용된다.", "적용됩니다.")
        .replace("대표적인 예다.", "대표적인 예입니다.")
        .replace("계속된다.", "계속됩니다.")
        .replace("종료한다.", "종료해 주세요.")
        .replace("지급하지 않는다.", "지급하지 않습니다.")
        .replace("있다.", "있습니다.")
        .replace("멈춘다.", "멈춥니다.")
        .replace("않는다.", "않습니다.")
        .replace("줄어든다.", "줄어듭니다.")
        .replace("문의한다.", "문의해 주세요.")
        .replace("수 없다.", "수 없습니다.")
        .replace("직원에게 이관한다.", "직원에게 문의해 주세요.")
        .replace("안내한다.", "안내해 드립니다.")
    )
