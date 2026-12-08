# 공부 중 스마트폰 딴짓 기록 및 실제 만진 횟수 비교 시스템

공부하는 책상 위에 놓인 스마트폰(`cell phone`, MS COCO class 67)을 YOLOv5로 검출하되, **책상 위에 계속 놓여 있는 폰(방치 상태)과 실제로 손으로 집어 들어 만진 순간(중심 좌표 이동 감지)을 구분**하여 기록하고, **사용자가 직접 센 실제 만진 횟수와 AI 기록 횟수를 비교·검증**하는 Edge–Service–Client 통합 시스템입니다.

---

## 1. 폴더 구조 (제출 규격 준수)

```text
Root/
├── Edge_System/            # YOLOv5 + 방치 폰 제외 & 위치 이동 기반 만짐 감지
├── Service_System/         # Django 이미지 블로그 + 실제 횟수 비교 & 오탐/메모 REST API
├── Client_System/          # Android Native App (목록 조회, 횟수 비교, 오탐 제외, 메모)
├── FinalTerm 보고서.pptx   # 최종 보고서
├── url.txt                 # 서비스 URL, 소스코드 GitHub 주소
├── README.md               # 실행 명령 및 환경변수 안내
└── PYTHONANYWHERE_DEPLOY.md # PythonAnywhere 클라우드 배포 가이드
```

---

## 2. 필요한 환경변수 이름 (보안 규칙: 실제 값은 저장소에 올리지 않음)

비밀번호, 토큰, 시크릿 키는 코드에 하드코딩하지 않고 환경변수로 주입합니다.

- `BLOG_HOST` : Django 서버 주소 (예: `http://127.0.0.1:8000` 또는 PythonAnywhere URL)
- `BLOG_USER` : Django 로그인 아이디 (`BLOG_TOKEN` 미설정 시 토큰 발급용)
- `BLOG_PASSWORD` : Django 로그인 비밀번호 (`BLOG_TOKEN` 미설정 시 토큰 발급용)
- `BLOG_TOKEN` : Django REST Framework Token 값 (Edge 및 Android 빌드 시 주입)
- `STUDENT_ID_LAST4` : 본인 학번 뒤 4자리 (게시글 제목 식별용)
- `DJANGO_SECRET_KEY` : Django 운영 환경 시크릿 키
- `DJANGO_DEBUG` : Django 디버그 여부 (`True` / `False`)
- `MOVE_THRESHOLD` : 책상 기준 좌표로부터 만짐 판정 이동 거리 임계값(px, 기본값 `45.0`)
- `COOLDOWN_SEC` : 중복 전송 방지 쿨타임(초, 기본값 `10.0`)

---

## 3. 실행 명령

> 참고: macOS/Linux에서 상위 폴더 이름에 콜론(`:`)이 포함되면 Python `venv`와 Android `gradlew`가 경로를 분리해 오류가 날 수 있으므로, 콜론이 없는 경로에서 실행하세요.

### (1) Service_System (Django 서버 실행)
```bash
cd Service_System
python3 -m venv myvenv
source myvenv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 0.0.0.0:8000
```
*(PythonAnywhere 클라우드 배포 절차는 `PYTHONANYWHERE_DEPLOY.md` 참고)*

### (2) Edge_System (노트북 웹캠 / 직접 촬영 영상 실행)
```bash
cd Edge_System
pip install -r requirements.txt

# 1) 75초 비교 시뮬레이션 (실제 5회 만짐 vs 기존 ch08 15회 vs 제안 알고리즘 5회)
python detect_phone.py --simulate

# 2) 실제 웹캠 실행 ('t' 키: 실제 만진 횟수 직접 카운트, 'r' 키: 기준점 재설정, 'q' 키: 종료)
export BLOG_HOST="http://127.0.0.1:8000"
export BLOG_TOKEN="<발급받은 토큰>"
export STUDENT_ID_LAST4="<학번 뒤 4자리>"
python detect_phone.py --source 0

# 3) 직접 촬영한 동영상 파일로 실행할 경우
python detect_phone.py --source /path/to/my_study_video.mp4
```

### (3) Client_System (Android 앱 빌드 및 실행)
```bash
cd Client_System
export BLOG_TOKEN="<발급받은 토큰>"
./gradlew assembleDebug
```
- Android Studio에서 `Client_System` 폴더를 열어 실행하거나, 빌드된 APK를 에뮬레이터/실기기에 설치합니다.
- 로컬 서버를 에뮬레이터에서 연결할 때 `10.0.2.2`가 차단되면 `adb reverse tcp:8000 tcp:8000` 실행 후 앱 상단 서버 입력란에 `http://127.0.0.1:8000`을 입력합니다.
- PythonAnywhere 배포 후에는 앱 상단 서버 입력란에 본인 클라우드 주소를 입력하고 **[서버 동기화]** → **[횟수 비교 계산]**을 실행합니다.
