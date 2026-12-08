# PythonAnywhere 클라우드 배포 가이드 (Service_System)

보고서 22페이지 요구조건에 따라 `Service_System`(Django 서버)을 PythonAnywhere에 배포하고 채점 종료일까지 유지하는 순서입니다.

---

## 1. GitHub 저장소 생성 및 푸시 (로컬 맥북)
1. GitHub에서 새 공개(Public) 저장소를 만듭니다 (예: `study-phone-tracker`).
2. `FinalTerm_Submit` 폴더를 콜론(`:`)이 없는 경로(예: `~/Projects/study-phone-tracker`)로 복사하거나, 바로 `FinalTerm_Submit` 폴더에서 원격 주소를 연결해 푸시합니다:
   ```bash
   cd FinalTerm_Submit
   git remote add origin https://github.com/<본인GitHub아이디>/study-phone-tracker.git
   git branch -M main
   git push -u origin main
   ```

---

## 2. PythonAnywhere 콘솔에서 코드 내려받기 및 가상환경 설정
PythonAnywhere 대시보드 → **Consoles** → **Bash** 클릭 후 아래 명령을 순서대로 입력합니다:

```bash
git clone https://github.com/<본인GitHub아이디>/study-phone-tracker.git
cd study-phone-tracker/Service_System

python3 -m venv myvenv
source myvenv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

DB 초기화 및 관리자 계정·토큰 생성:
```bash
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
# (아이디/비밀번호 입력)

# DRF 토큰 확인 (Edge/Client에서 환경변수 BLOG_TOKEN으로 사용)
python manage.py shell -c "from django.contrib.auth.models import User; from rest_framework.authtoken.models import Token; u = User.objects.first(); t, _ = Token.objects.get_or_create(user=u); print('TOKEN:', t.key)"
```

---

## 3. PythonAnywhere Web 탭 설정
PythonAnywhere 대시보드 → **Web** → **Add a new web app** → **Manual configuration** → Python 3.x 선택 후 아래 4곳을 설정합니다:

1. **Source code**: `/home/<본인계정>/study-phone-tracker/Service_System`
2. **Virtualenv**: `/home/<본인계정>/study-phone-tracker/Service_System/myvenv`
3. **WSGI configuration file** 클릭 후 내용을 아래처럼 수정:
   ```python
   import os
   import sys

   path = '/home/<본인계정>/study-phone-tracker/Service_System'
   if path not in sys.path:
       sys.path.insert(0, path)

   os.environ['DJANGO_SETTINGS_MODULE'] = 'mysite.settings'
   os.environ['DJANGO_SECRET_KEY'] = '여기에-본인만의-랜덤-문자열-입력'
   os.environ['DJANGO_DEBUG'] = 'False'

   from django.core.wsgi import get_wsgi_application
   application = get_wsgi_application()
   ```
4. **Static files** 섹션에 2줄 추가:
   - URL: `/static/` → Directory: `/home/<본인계정>/study-phone-tracker/Service_System/staticfiles`
   - URL: `/media/` → Directory: `/home/<본인계정>/study-phone-tracker/Service_System/media`

마지막으로 상단 초록색 **Reload** 버튼을 클릭하고, `https://<본인계정>.pythonanywhere.com/` 및 `https://<본인계정>.pythonanywhere.com/api_root/Post/`가 열리는지 확인합니다!

---

## 4. 배포된 클라우드 주소로 Edge + Client 연동 테스트 (보고서 15·20페이지 증빙용)
1. 맥북 터미널에서 Edge 웹캠 실행 (본인 학번 뒤 4자리와 클라우드 주소·토큰 지정):
   ```bash
   export BLOG_HOST="https://<본인계정>.pythonanywhere.com"
   export BLOG_TOKEN="<2단계에서 발급받은 토큰>"
   export STUDENT_ID_LAST4="<본인 학번 뒤 4자리>"
   /tmp/study_tracker_venv/bin/python Edge_System/detect_phone.py --source 0
   ```
2. 책상 위에 폰을 올려두고 초록 박스(`ON DESK`)가 뜨는지 확인한 뒤, 손으로 폰을 집어 들어 빨간 박스(`PICKED UP`)가 뜨며 서버로 `status=201` 업로드되는 장면을 캡처·녹화합니다.
3. 브라우저에서 `https://<본인계정>.pythonanywhere.com/`을 새로고침해 같은 학번 4자리 게시글이 올라온 화면을 캡처합니다.
4. Android 앱 상단 서버 입력창에 `https://<본인계정>.pythonanywhere.com`을 입력하고 **[서버 동기화]**를 눌러 같은 게시글과 비교 일치율이 뜨는 화면을 캡처합니다.
5. `url.txt`에 실제 배포 URL과 GitHub 주소를 적어 마지막으로 커밋·푸시합니다.
