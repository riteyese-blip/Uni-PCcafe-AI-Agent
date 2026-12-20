# 유년식 PC방 상담원 유니

9장 ch9_starter를 수정한 터미널용 인지감성 멀티 에이전트다. 손님이 유료게임을 실행한 채 다른 일을 할 때 이용시간이 왜 줄어드는지, 자리를 옮긴 뒤 장애 시간을 얼마나 보상받을 수 있는지 안내한다. 규정은 PDF에서 검색하고 좌석과 거래 상태는 별도 FastMCP 서버에서 확인한다.

모든 회원, 좌석, 장애와 거래는 가상이다. 승인 후 환불 상태와 보상 원장이 실제로 바뀌는 범위는 실행 중인 실습용 서버 메모리뿐이다. 실제 결제 취소, 좌석 통제, 직원 호출과 개인정보 조회는 하지 않는다. 종료하면 가상 변경 사항이 초기화된다.

## 1. 설치와 실행

압축을 풀고 VS Code에서 README.md와 project.py가 있는 폴더를 연다. 아래 명령은 Windows PowerShell과 Python 3.12 기준이다. 수업용 가상환경이 이미 준비됐다면 해당 Python으로 실행해도 된다. 가상환경 활성화 과정은 생략할 수 있다.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe project.py --offline
~~~

키 없는 시험에서는 9장과 같은 그래프, PDF 로더, 실제 MCP 서버를 사용한다. 감정 추정, 작업 지시와 문구 선택에는 규칙을 쓰고 검색에는 문자 2그램 유사도와 필수 조항 번호를 쓴다. 이 결과를 Gemini 실험으로 보고하지 않는다.

**Gemini로 실행하기**

1. .env.example은 수업 원본 그대로 두고 같은 폴더에 복사본을 만든 다음 이름을 .env로 바꾼다. .env.txt로 저장되지 않도록 확인한다.
2. 복사본에서 GEMINI_API_KEY에 개인 키를 입력하고 저장한다. 원본의 다른 설정은 유지한다. 키를 소스나 채팅에 입력하지 않는다.
3. 아래 명령을 실행한다. 실제 모델과 임베딩 호출에는 요금이 발생할 수 있다.

~~~powershell
.\.venv\Scripts\python.exe project.py
~~~

수업에서 지정한 모델은 gemini-3.8-flash와 gemini-embedding-001이다. 계정에서 쓸 수 없는 모델이라면 .env에 UNI_MODEL 및 UNI_EMBED_MODEL을 각각 지원되는 생성 모델과 임베딩 모델 이름으로 지정한다. 두 옵션은 선택 사항이다. 실제 API 모드에서 첫 검색은 PDF 조항 임베딩을 만들기 때문에 시간이 걸릴 수 있다. 키가 없거나 요청이 실패할 때 규칙 모드의 답변을 실제 API 결과로 대체하지 않는다.

**고객과 개발자 화면을 분리하기**

두 번째 PowerShell 터미널에서 같은 폴더로 이동한 뒤 아래 명령을 실행한다.

~~~powershell
.\.venv\Scripts\python.exe watch_log.py
~~~

한쪽은 고객용 채팅, 다른 쪽은 개발자용 이벤트로 사용한다. 창은 직접 두 개를 연다. 한 창에서 동시에 보려면 project.py에 --verbose를 붙인다. 실행기와 FastMCP가 출력하는 초기 경고는 고객용 터미널에도 표시될 수 있다. LangChainBetaWarning은 수업 MCPAdapter의 베타 경고다.

이하 명령의 python은 설치에 사용한 가상환경의 Python이다. PowerShell에서 가상환경을 활성화하지 않았다면 python 대신 .\.venv\Scripts\python.exe를 사용한다.

## 2. 대화와 승인

명령 옵션이 없으면 연속 대화한다. 종료나 /로그아웃을 입력하면 프로세스가 끝난다. 다시 실행하면 새 대화로 시작한다. 한 프로세스를 한 좌석의 한 고객으로 가정한다. 다른 고객이 사용할 때는 반드시 종료 후 새로 시작한다. 같은 대화 안에서는 이전 문의의 주제, 게임, 가상 거래번호, 경고 횟수를 참고한다.

- 요금과 일반 문의는 바로 답한다. 예를 들어 “5천원 충전하면 몇 시간인가요?”라고 입력한다.
- “T1003 환불 가능해요?”에는 자격만 안내한다. 이어서 “그럼 환불해 주세요”라고 하면 승인 대기로 들어간다.
- 승인이나 네를 입력하면 서버가 조건을 다시 확인한다. 거절이나 취소는 변경 없이 끝낸다. 보류는 미처리 상태로 해당 세션을 종료한다. 다른 프로세스에서는 재개할 수 없다.
- 장애 보상 승인 대기 중 추가 보상 요구나 강한 불만을 표시하면 직원에게 이관한다. 직원 이관은 상태와 안내를 남기는 모사다.
- 상대를 향한 직접적인 폭언에는 한 번 자제를 요청한다. 두 번째에는 이관 후 대화를 끝낸다. 불편에 대한 감탄사와 폭언은 구별한다.

## 3. 비교 시연

아래 예시는 하나씩 선택해서 실행한다. --offline을 빼면 본인 키를 쓰는 실제 모델 경로다. --case의 자동 승인과 거절은 시연용 입력이다. 직접 메시지를 넣거나 연속 상담하는 경우에는 키보드로 결정한다.

~~~powershell
python project.py --offline --case neutral
python project.py --offline --case anxious
python project.py --offline --case angry
python project.py --offline --case reward
python project.py --offline --case reward --decision reject
python project.py --offline --case refund --decision approve
python project.py --offline --case handoff
python project.py --offline --case missing
python project.py --offline --case unknown
python project.py --offline --message "발로도 유료게임인가요?"
~~~

**한 흐름에서 네 기능 보이기**

1. 채팅과 로그 터미널을 연다. “자리를 옮겼어요. 이전 자리에서 멈춘 시간 보상해 주세요. 걱정돼요.”라고 묻는다.
2. 감정 분석, search_policy, 6.2항과 6.3항, get_fault_history 결과 13분, paused를 확인한다.
3. 승인하면 compensate_time이 호출되고 compensated_mock으로 끝난다. 같은 문의를 다시 하면 중복 보상이 차단된다.
4. 거절이나 추가 보상 이관도 보여주려면 새 프로세스를 시작한다. 가상 세션에서만 처리하므로 실제 매장 시스템은 바뀌지 않는다.

**감정만 변경하기**

“왜 이용시간이 빨리 줄어들어요?”와 뒤에 “너무 불안해요.” 또는 “짜증 나요.”만 추가한 입력을 비교한다. 동일한 게임 상태와 차감 기준을 유지하고 감정 및 첫 문장 차이를 관찰한다.

**시스템 정보만 변경하기**

같은 채팅에서 기본 질문을 한 번 하고 data/store.json의 seats 아래 45번 자리에서 "game": "롤"을 "game": null로 변경해 저장한다. null에는 따옴표가 없다. 같은 문장으로 다시 질문해 현재 추가 차감 여부를 비교한다. 끝나면 "롤"로 복구한다. 게임 값은 조회 때마다 다시 읽는다. 다른 데이터는 서버 시작 시 로드하므로 바꾼 뒤 재시작한다. test_flow.py는 임시 사본에서 이 비교를 실행한다.

## 4. 가상 시스템과 경계

| 데이터 | 의미 |
|---|---|
| 45번 | 현재 좌석. 처음에는 롤이 실행 중이다. |
| 32번 | 이전 좌석. 이용 구간 18시~18시 43분과 장애 구간 18시 30분~18시 45분이 겹친 13분만 보상한다. |
| T1001 | 번호를 생략했을 때의 기본 미사용 충전 건 |
| T1002 | 일부 사용한 충전 건. 직원 이관 |
| T1003 / T1006 | 타 계정 오충전. 각각 미사용과 일부 사용 |
| T1004 | 중복 결제 확인. 원거래 T1002는 유지 |
| T1005 / T1007 | 확인된 결제 오류와 확인 중인 오류 |
| T2001 / T9999 | 타인 거래와 없는 거래. 동일한 조회 불가 응답 |

거래 판단은 서버의 고정 가상 세션에서 수행한다. 결제 내역 전체를 나열하는 권한은 에이전트에 주지 않는다. 게임 별칭은 롤, 발로, 옵치, 배그, 메이플이다. 유료게임 실행시간에는 약 33%가 추가 차감된다. 종료 시각을 계산할 때는 고객이 직접 입력한 남은 시간과 실행 조건을 사용한다. 유료게임 실행 중 120분이 남았다면 약 90분 이용 가능하다. 현재 상태만으로 과거 차감 원인을 추정하지 않는다.

실행 중인 PC의 고장은 자동 수리하지 않는다. 직원 이관과 점검 대기 표시를 모사한다. PC 자체가 작동하지 않을 때는 카운터에 직접 문의한다.

## 5. 코드와 수업 예제의 대응

| 파일 | 역할 |
|---|---|
| config.py | 모델과 문서 경로, 감정별 응대, 허용 도구, 가상 예문 |
| mcp_server.py, data/store.json | 실제 별도 MCP 서버와 가상 시스템. 거래 소유자, 사용 여부, 장애 구간 및 중복 처리 검증 |
| rag_tools.py, data/uni_policy.pdf | 기존 PyMuPDFLoader와 조항 분할, Google 임베딩 및 InMemoryVectorStore, 출처와 페이지 |
| data/uni_policy.txt | PDF와 같은 조항의 편집용 텍스트. PDF 대신 사용 시 config.DOC_FILE을 변경한다. |
| project.py | StateGraph, 감정 분석, 조사 감독과 담당 호출, 응대, interrupt와 Command, 가상 처리 |
| counsel.py | 문의 유형과 별칭 판독, 필수 근거 대조, 예상 시간 계산, 안전한 응대 문구 |
| mcp_io.py | 수업의 unpack 함수를 공통 처리기로 분리 |
| watch_log.py | 개발자용 로그 화면 |
| 구조도.md, AI와_수정하기.md | 논문용 4-2 구조도와 실제 변경점 |

Gemini 모드에서는 구조화된 감정·의도 분석과 감독, 문서·시스템 담당, 답변 작성에 모델을 사용한다. 감독은 선택된 범위에서 담당자를 호출한다. 문서와 시스템 담당의 조회 결과를 코드가 직접 보존한다. 도구 호출이 생략되면 필수 조회를 코드로 수행한다. 검색 상위 3건과 업무별 규정 번호 대조를 구분한다. 결과 검증 후 모델은 허용된 첫 문구를 고르고, 코드가 확인한 사실을 조합한다. 생성 모델에 금액·승인 결과를 자유롭게 작성하게 하지 않는다.

조사 담당의 도구는 get_running_game, check_premium_game, get_seat_status, get_fault_history, get_payment_status, check_refund_eligibility다. request_refund와 compensate_time은 고객 승인 후에만 실행한다. report_seat_fault는 현재 좌석 장애 이관 시에만 실행한다. 실제 운영 환경에 필요한 사용자 인증, 결제사 연동, 내구성 있는 저장소, 관리자 수신 시스템은 포함하지 않았다.

## 6. 재현 시험과 한계

~~~powershell
python test_server.py
python test_graph.py
python test_flow.py
python test_agents.py
~~~

- test_server.py는 실제 별도 서버의 9개 MCP 도구와 접근 제한, 미승인 및 중복 처리 방지 등을 검사한다.
- test_graph.py는 실제 LangGraph에 모의 응답을 넣어 승인과 거절, 즉시 이관 7건을 검사한다.
- test_flow.py는 36개 조항의 PDF와 별도 MCP 서버를 사용한다. 기본 예시 데이터로 돌리는 키 없는 통합 시험 50건이다.
- test_agents.py는 생성 모델과 임베딩 출력을 모의로 대체해 온라인용 담당자 연결, 도구 선택, 벡터 저장소, 출처 전달을 검사한다. Gemini API의 실제 응답 품질은 검증하지 않았다.

로그는 results 폴더에 실행별 JSONL로 저장한다. analysis, tool_start, tool_end, retrieval, mcp_result, research, write, paused, approval, finish 등을 볼 수 있다. call_id로 도구 호출을 연결한다. ranked는 검색으로 얻은 후보이고 required는 업무별 필수 조항이다. 고객 원문이나 원본 결제 기록은 로그에 넣지 않는다. 시연에는 가상 데이터만 입력한다. 실제 모드에서는 문의가 외부 모델로 전달되며 입력 정제는 모든 개인정보를 식별하지 못한다.

규칙 모드는 등록된 표현과 별칭에 의존한다. 한 문장에 여러 업무가 섞이거나 반어법을 쓰면 잘못 분류할 수 있다. 테스트 결과는 준비한 입력의 처리 경로를 확인한 것이며 공감 품질의 통계적 평가가 아니다. .env, results, 개인 자료와 가상환경을 저장소에 올리지 않는다.
