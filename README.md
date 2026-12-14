# Plant Watering AGV · 자동 급수 관제 서버

화분의 수분이 임계값 아래로 내려가면 서버가 급수 작업을 만듭니다. AGV가 해당 화분에 도착한 뒤에만 급수 장치에 명령을 보내고, 완료 보고를 받으면 급수 이력을 남깁니다.

**5인 팀 · 2026.08**　|　팀장 · 백엔드 설계 및 구현 · 펌웨어 연동 지원  
**Python · FastAPI · Pydantic · SQLite · HTTP/JSON**

## 센서가 같은 상태를 여러 번 보내면 어떻게 될까?

같은 화분에 진행 중인 작업이 있는지 확인해 중복 요청을 막았습니다. 완료 보고가 재전송되면 이미 완료된 작업을 확인하고 성공 이력을 다시 쓰지 않습니다. 작업과 이벤트 로그를 저장할 때는 SQLite 연결을 공유해 별도 연결 간의 쓰기 충돌을 줄였습니다.

| 장치의 요청 | 서버의 처리 |
| --- | --- |
| 센서가 건조 상태를 보고 | 상태 변화와 활성 작업을 확인해 `QUEUED` 작업 생성 |
| AGV가 명령 조회 | `GO`와 작업·화분 ID를 반환하고 작업을 `MOVING`으로 변경 |
| AGV가 작업 ID와 `STOP` 보고 | 해당 작업의 도착 상태를 `ARRIVED`로 기록 |
| 급수 장치가 명령 조회 | `WATER`와 목표 급수량을 반환하고 `WATERING`으로 변경 |
| 장치가 `COMPLETED` 보고 | 성공 이력 저장. 남은 활성 작업이 없으면 다음 AGV 조회에서 `RETURN` 전달 |

장치가 보내는 값은 `STOP`이고, `ARRIVED`는 서버 내부 작업 상태입니다. 두 값의 구분과 중복 보고 처리를 [자동 테스트](test_watering_flow.py)에서 확인할 수 있습니다.

[API 구현](app/main.py) · [요청 검증](app/schemas.py) · [작업·로그 처리](app/services.py) · [DB 초기화](app/db.py)

## 장비 없이 재현하기

Python 3.11 이상에서 저장소 루트에 새 가상환경을 만듭니다. 아래는 Bash 기준입니다.

```bash
python3 -m venv .venv-local
source .venv-local/bin/activate
python -m pip install -r requirements.txt httpx
python -m unittest -v test_watering_flow
```

각 테스트는 별도 임시 SQLite DB와 FastAPI 테스트 클라이언트를 사용합니다. 세 가지 검사는 반복 수분 보고, 허용되지 않는 도착 신호, 이동·급수·중복 완료·복귀 흐름을 다룹니다. 실제 차량 이동, 모터 작동 및 급수량 보정은 검증 범위 밖입니다.

## 서버 실행

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --log-config logging_config.json
```

[로컬 Swagger UI](http://127.0.0.1:8000/docs)에서 요청을 보낼 수 있습니다. 기본 DB 파일은 `plant_agv.db`이며, 별도 파일을 사용하려면 실행 전에 `DB_PATH`를 지정합니다. 새 DB에는 화분 1·2가 생성됩니다. 급수 후 수분은 센서가 다시 측정한 값으로 갱신합니다.

[API 명세](API_SPEC.md) · [장치별 연동과 점검 순서](TEAM_HANDOFF.md)
