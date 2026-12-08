import os
import requests

HOST = os.environ.get('BLOG_HOST', 'http://127.0.0.1:8000')
USERNAME = os.environ.get('BLOG_USER', '')
PASSWORD = os.environ.get('BLOG_PASSWORD', '')
TOKEN = os.environ.get('BLOG_TOKEN', '')

if not TOKEN:
    if not USERNAME or not PASSWORD:
        raise SystemExit("환경변수 BLOG_TOKEN 또는 BLOG_USER/BLOG_PASSWORD를 설정해 주세요.")
    res = requests.post(HOST + '/api-token-auth/', {
        'username': USERNAME,
        'password': PASSWORD,
    })
    res.raise_for_status()
    TOKEN = res.json()['token']

# 인증이 필요한 요청에 Token 헤더 첨부
headers = {'Authorization': 'Token ' + TOKEN, 'Accept': 'application/json'}

# Post Create
data = {
    'author': 1,
    'title': f"[{os.environ.get('STUDENT_ID_LAST4', '0000')}] API 테스트 게시물",
    'text': 'API 테스트 본문',
    'created_date': '2026-12-08T18:00:00+09:00',
    'published_date': '2026-12-08T18:00:00+09:00',
}
with open('media/images/pig.png', 'rb') as img_file:
    res = requests.post(HOST + '/api_root/Post/', data=data, files={'image': img_file}, headers=headers)
print(res.status_code)
print(res.json())
