import os
import math
import time
import pathlib
from datetime import datetime
try:
    import cv2
except ImportError:
    cv2 = None
try:
    import requests
except ImportError:
    requests = None


class ChangeDetection:
    """
    [교수님 피드백 반영: 책상 위에 계속 놓여 있는 폰 처리 & 실제 만진 횟수 카운트]
    기존 ch08 기본 시스템은 단순히 객체가 '없다가 나타날 때(0 -> 1)'만 감지하여:
      1) 책상 위에 폰을 계속 올려두면 처음에 1번 찍힌 뒤, 손이나 몸에 잠깐 가려졌다 다시 보일 때마다
         만지지도 않았는데 0 -> 1로 오탐되어 수십 장이 중복 업로드됨.
      2) 반대로 책상 위에 계속 놓여 있는 상태(1 -> 1)에서 폰을 집어 들면 감지를 못 함.

    [해결 알고리즘 (Stationary vs Picked-up 구분)]
      - 검출된 'cell phone'(COCO class 67) 바운딩 박스의 중심점 (cx, cy)을 추적합니다.
      - 책상 위에 처음 놓인 기준 위치(anchor_pos)에서 이동 거리(dist)가 MOVE_THRESHOLD(예: 45px) 미만이면
        '책상 위 방치 상태(STATIONARY)'로 판단하여 업로드하지 않습니다 (잠깐 가려졌다가 같은 자리에 다시 나타나도 무시).
      - 사용자가 폰을 손으로 집어 들어 중심점이 기준 위치에서 MOVE_THRESHOLD 이상 움직이고,
        연속 ACTIVE_FRAMES 이상 유지되면 '실제 폰을 만진 상태(PICKED_UP)'로 판정하여 서버로 1회 전송합니다.
      - 한 번 기록된 후에는 다시 책상에 내려놓거나 COOLDOWN_SEC(예: 10초)가 지날 때까지 중복 기록을 방지합니다.
    """

    CELL_PHONE_CLS = 67  # MS COCO 데이터셋에서 'cell phone' 클래스 번호

    def __init__(self, names):
        self.names = names
        self.result_prev = [0 for _ in range(len(names))]

        # 보안 규칙 준수: 환경변수에서 서버 주소, 계정, 학번 뒤 4자리를 읽어옴 (비밀번호 하드코딩 금지)
        self.HOST = os.environ.get("BLOG_HOST", "http://127.0.0.1:8000")
        self.username = os.environ.get("BLOG_USER", "")
        self.password = os.environ.get("BLOG_PASSWORD", "")
        self.student_last4 = os.environ.get("STUDENT_ID_LAST4", "0000")

        # 피드백 반영 파라미터 (책상 위 방치 vs 실제 만짐 구분)
        self.MOVE_THRESHOLD = float(os.environ.get("MOVE_THRESHOLD", "45.0"))  # 픽셀 단위 이동 임계값
        self.COOLDOWN_SEC = float(os.environ.get("COOLDOWN_SEC", "10.0"))      # 동일 만짐 중복 방지 쿨타임(초)
        self.ACTIVE_FRAMES_REQ = int(os.environ.get("ACTIVE_FRAMES", "3"))     # 노이즈 방지용 연속 움직임 프레임 수

        # 상태 추적 변수
        self.anchor_pos = None          # 책상 위에 놓여 있는 폰의 기준 좌표 (cx, cy)
        self.prev_pos = None            # 직전 프레임의 폰 좌표 (cx, cy)
        self.active_streak = 0          # 연속으로 움직임이 감지된 프레임 수
        self.is_touching = False        # 현재 한 번의 '만짐(딴짓)' 세션이 진행 중인지 여부
        self.stationary_frames = 0      # 다시 제자리에 가만히 놓인 연속 프레임 수
        self.last_send_time = 0.0       # 마지막 서버 전송 시각
        self.recorded_touch_count = 0   # 시스템이 기록한 총 폰 만짐 횟수

        self.token = ""
        self.title = ""
        self.text = ""
        self._login()

    def _login(self):
        """Django 서버에서 인증 토큰(Token) 발급"""
        env_token = os.environ.get("BLOG_TOKEN", "")
        if env_token:
            self.token = env_token
            print(f"[Auth] Loaded token from environment variable.")
            return

        try:
            res = requests.post(
                self.HOST + "/api-token-auth/",
                {"username": self.username, "password": self.password},
                timeout=5,
            )
            res.raise_for_status()
            self.token = res.json()["token"]
            print(f"[Auth] Login success. Token issued.")
        except Exception as e:
            print(f"[Auth Warning] Server token issue failed ({e}). Will retry or run in local log mode.")

    @staticmethod
    def _calc_distance(p1, p2):
        if p1 is None or p2 is None:
            return 0.0
        return math.hypot(p1[0] - p2[0], p1[1] - p2[1])

    def update_phone_state(self, phone_boxes, save_dir, image):
        """
        매 프레임마다 검출된 cell phone 바운딩 박스 리스트를 받아
        '책상 위 방치(STATIONARY)'인지 '실제 손으로 집어 듦(PICKED_UP)'인지 판별합니다.

        :param phone_boxes: [(x1, y1, x2, y2, conf), ...] 형태의 cell phone 검출 리스트
        :param save_dir: 로컬 이미지 저장 폴더 경로 (Path 객체 또는 문자열)
        :param image: 현재 프레임 (OpenCV BGR 이미지)
        :return: (status_str, move_dist, recorded_count)
        """
        now_ts = time.time()

        # 1) 화면에 스마트폰이 아예 없는 경우
        if not phone_boxes:
            self.active_streak = 0
            self.stationary_frames += 1
            # 15프레임 이상 화면에서 사라지거나 내려놓으면 현재 만짐 세션 종료 처리
            if self.stationary_frames >= 15:
                self.is_touching = False
            return "NO_PHONE", 0.0, self.recorded_touch_count

        # 가장 신뢰도(conf)가 높은 스마트폰 1개 선택
        best_box = max(phone_boxes, key=lambda b: b[4])
        x1, y1, x2, y2, conf = best_box
        cx = (x1 + x2) / 2.0
        cy = (y1 + y2) / 2.0
        curr_pos = (cx, cy)

        # 2) 처음 책상 위에서 스마트폰이 발견된 경우 -> 그 위치를 기준점(anchor_pos)으로 등록만 하고 전송하지 않음!
        if self.anchor_pos is None:
            self.anchor_pos = curr_pos
            self.prev_pos = curr_pos
            print(f"[Desk Init] 책상 위 기본 폰 위치 등록: ({int(cx)}, {int(cy)}) - 방치 상태(기록 안 함)")
            return "STATIONARY_INIT", 0.0, self.recorded_touch_count

        # 기준 위치(책상 위 놓인 자리)로부터의 거리 & 직전 프레임으로부터의 순간 이동량 계산
        dist_from_anchor = self._calc_distance(curr_pos, self.anchor_pos)
        frame_delta = self._calc_distance(curr_pos, self.prev_pos)
        self.prev_pos = curr_pos

        # 3) 책상 위 기준 위치 근처에 가만히 놓여 있는 경우 (잠깐 손에 가려졌다가 다시 보인 경우도 포함!)
        if dist_from_anchor < self.MOVE_THRESHOLD:
            self.active_streak = 0
            self.stationary_frames += 1
            # 기준 위치 미세 보정 (조명/흔들림 적응)
            self.anchor_pos = (
                0.9 * self.anchor_pos[0] + 0.1 * curr_pos[0],
                0.9 * self.anchor_pos[1] + 0.1 * curr_pos[1],
            )
            if self.stationary_frames >= 10:
                self.is_touching = False
            return "STATIONARY_ON_DESK", dist_from_anchor, self.recorded_touch_count

        # 4) 기준 위치에서 MOVE_THRESHOLD 이상 벗어남 (손으로 폰을 집어 들었거나 이동시킴)
        self.active_streak += 1
        self.stationary_frames = 0

        # 만약 새로운 위치에서 오랫동안(예: 60프레임 이상) 움직임(frame_delta < 5px)이 전혀 없다면
        # 폰을 다른 자리에 내려놓은 것이므로 기준 위치(anchor_pos)를 새 자리로 갱신하고 만짐 종료!
        if frame_delta < 5.0 and self.active_streak > 60:
            self.anchor_pos = curr_pos
            self.is_touching = False
            self.active_streak = 0
            print(f"[Desk Reset] 새로운 책상 위치로 폰 내려놓음: ({int(cx)}, {int(cy)})")
            return "STATIONARY_NEW_POS", 0.0, self.recorded_touch_count

        # 5) 연속 ACTIVE_FRAMES_REQ 이상 뚜렷하게 이동했고, 아직 이번 만짐 세션이 기록되지 않았으며 쿨타임이 지난 경우
        cooldown_ok = (now_ts - self.last_send_time) >= self.COOLDOWN_SEC
        if self.active_streak >= self.ACTIVE_FRAMES_REQ and (not self.is_touching) and cooldown_ok:
            self.is_touching = True
            self.last_send_time = now_ts
            self.recorded_touch_count += 1

            self.title = f"[{self.student_last4}] 스마트폰 만짐 감지 #{self.recorded_touch_count}"
            self.text = (
                f"cell phone 만짐 감지 (이동거리: {int(dist_from_anchor)}px, "
                f"정확도: {conf:.2f}, 누적 기록: {self.recorded_touch_count}회)"
            )

            # 이미지 위에 상태 텍스트와 기준점->현재점 화살표를 그려서 저장/전송
            annotated = image.copy() if (image is not None and hasattr(image, "copy")) else image
            if cv2 is not None and annotated is not None:
                cv2.circle(annotated, (int(self.anchor_pos[0]), int(self.anchor_pos[1])), 6, (0, 255, 0), -1)
                cv2.circle(annotated, (int(cx), int(cy)), 6, (0, 0, 255), -1)
                cv2.line(
                    annotated,
                    (int(self.anchor_pos[0]), int(self.anchor_pos[1])),
                    (int(cx), int(cy)),
                    (0, 0, 255),
                    2,
                )
                cv2.rectangle(annotated, (int(x1), int(y1)), (int(x2), int(y2)), (0, 0, 255), 2)
                cv2.putText(
                    annotated,
                    f"PICKED UP #{self.recorded_touch_count} (Move:{int(dist_from_anchor)}px)",
                    (int(x1), max(25, int(y1) - 10)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 0, 255),
                    2,
                )

            self.send(save_dir, annotated)
            return "PICKED_UP_SENT", dist_from_anchor, self.recorded_touch_count

        return "MOVING", dist_from_anchor, self.recorded_touch_count

    def add(self, names, detected_current, save_dir, image, phone_boxes=None):
        """
        기존 ch08 detect.py의 cd.add(...) 호출 방식과 하위 호환을 유지하면서,
        phone_boxes가 전달되면 책상 위 방치 폰 구분 알고리즘(update_phone_state)을 실행합니다.
        """
        if phone_boxes is not None:
            return self.update_phone_state(phone_boxes, save_dir, image)

        # phone_boxes가 없을 때의 기본 폴백 (cell phone 클래스만 체크)
        change_flag = 0
        idx = self.CELL_PHONE_CLS
        if idx < len(self.result_prev):
            if self.result_prev[idx] == 0 and detected_current[idx] == 1:
                if (time.time() - self.last_send_time) >= self.COOLDOWN_SEC:
                    change_flag = 1
                    self.last_send_time = time.time()
                    self.recorded_touch_count += 1
                    self.title = f"[{self.student_last4}] cell phone 감지 #{self.recorded_touch_count}"
                    self.text = f"cell phone (누적 {self.recorded_touch_count}회)"
        self.result_prev = detected_current[:]
        if change_flag == 1:
            self.send(save_dir, image)

    def send(self, save_dir, image):
        """감지된 이미지를 로컬 폴더에 저장하고 Django REST API(/api_root/Post/)로 전송"""
        now = datetime.now()
        save_path = (
            pathlib.Path(os.getcwd())
            / pathlib.Path(save_dir)
            / "detected"
            / str(now.year)
            / str(now.month)
            / str(now.day)
        )
        save_path.mkdir(parents=True, exist_ok=True)
        full_path = save_path / f"{now.hour}-{now.minute}-{now.second}-{now.microsecond}.jpg"

        dst = cv2.resize(image, dsize=(640, 480), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(full_path), dst)

        print(f"[{now.strftime('%Y-%m-%d %H:%M:%S')}][Edge -> Server] 전송 시도: {self.title} | {self.text} | 파일: {full_path}")

        if not self.token:
            self._login()

        headers = {"Accept": "application/json"}
        if self.token:
            # Django REST Framework TokenAuthentication 및 수업 설정 호환
            auth_prefix = os.environ.get("AUTH_PREFIX", "Token")
            headers["Authorization"] = f"{auth_prefix} {self.token}"

        data = {
            "author": 1,
            "title": self.title,
            "text": self.text,
            "created_date": now.isoformat(),
            "published_date": now.isoformat(),
        }
        try:
            with open(full_path, "rb") as img_f:
                files = {"image": img_f}
                res = requests.post(
                    self.HOST + "/api_root/Post/",
                    data=data,
                    files=files,
                    headers=headers,
                    timeout=5,
                )
                print(f"[Server Response] status={res.status_code}")
        except Exception as e:
            print(f"[Send Error] 서버 전송 실패 ({e})")
