import customtkinter as ctk
from tkinter import filedialog
import threading
import time
import re
import json
import os
from pathlib import Path
import pyautogui
import pyperclip

# =========================
# 상수 설정
# =========================
APP_NAME    = "JAMYUN2"
PASSWORD    = "jamyun2"
MY_NICKNAME  = "JAMYUN2"
TRIGGER_USER = "RuleofArt"  # b [채팅] 트리거를 사용할 특정 유저
POLL_DELAY   = 0.05   # 로그 폴링 간격 (초)
TYPE_DELAY   = 0.05   # 키 입력 전 대기 (초)

# =========================
# 설정 파일 경로
# =========================
config_dir  = Path(os.getenv("LOCALAPPDATA")) / APP_NAME
config_dir.mkdir(parents=True, exist_ok=True)
config_file = config_dir / "config.json"

# =========================
# UI 모드
# =========================
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

# =========================
# 공통 유틸
# =========================
def type_text(text: str) -> None:
    """채팅창에 text를 붙여넣고 전송한다."""
    pyautogui.press("t")
    time.sleep(TYPE_DELAY)
    pyperclip.copy(text)
    pyautogui.hotkey("ctrl", "v")
    pyautogui.press("enter")


# =========================
# 정규식 패턴 (모듈 수준 컴파일 — 재사용)
# =========================
CHAT_PATTERN = re.compile(r"\[CHAT\]\s<(.+?)>\s(.+)")

# [CHAT] [VERIFY] Enter code <코드> in chat ... 형식만 잡음
# 예: [CHAT] [VERIFY] Enter code kizncy in chat within 3 min...
VERIFY_PATTERN = re.compile(
    r"\[CHAT\]\s\[VERIFY\]\s+Enter code\s+(\w+)\s+in chat",
    re.IGNORECASE
)


# =========================
# 로그인 창
# =========================
class LoginWindow(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.title("Login")
        self.geometry("420x260")
        self.resizable(False, False)
        self.configure(fg_color="#111111")

        ctk.CTkLabel(
            self, text="Minecraft VERIFY Bot",
            font=("Arial", 30, "bold")
        ).pack(pady=(35, 10))

        ctk.CTkLabel(
            self, text="비밀번호를 입력하세요",
            text_color="#aaaaaa"
        ).pack()

        self.password_entry = ctk.CTkEntry(
            self, placeholder_text="Password",
            show="*", width=260, height=42, corner_radius=12
        )
        self.password_entry.pack(pady=25)
        # Enter 키로도 로그인 가능
        self.password_entry.bind("<Return>", lambda _: self.login())

        ctk.CTkButton(
            self, text="LOGIN",
            width=260, height=42, corner_radius=12,
            command=self.login
        ).pack()

        self.status_label = ctk.CTkLabel(self, text="", text_color="red")
        self.status_label.pack(pady=10)

    def login(self):
        if self.password_entry.get() == PASSWORD:
            self.destroy()
            App().mainloop()
        else:
            self.status_label.configure(text="비밀번호가 올바르지 않습니다")


# =========================
# 메인 앱
# =========================
class App(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.title("Minecraft VERIFY Bot")
        self.geometry("820x620")
        self.resizable(False, False)

        self.running     = False
        self.last_chat   = ""
        self.last_code   = ""
        self.log_path_var = ctk.StringVar()

        self.load_config()
        self._build_ui()

        self.log("프로그램 시작")
        self.log("latest.log 선택 후 시작 버튼을 누르세요")

    # --------------------------------------------------
    # UI 구성
    # --------------------------------------------------
    def _build_ui(self):
        # 제목
        ctk.CTkLabel(
            self, text="Minecraft VERIFY Bot",
            font=("Arial", 34, "bold")
        ).pack(pady=(20, 5))

        ctk.CTkLabel(
            self, text="VERIFY 코드 자동 입력 + 채팅 따라쓰기",
            text_color="#aaaaaa", font=("Arial", 14)
        ).pack(pady=(0, 15))

        # 경로 프레임
        path_frame = ctk.CTkFrame(self)
        path_frame.pack(fill="x", padx=20, pady=10)

        ctk.CTkLabel(
            path_frame, text="Minecraft latest.log 경로"
        ).pack(anchor="w", padx=10, pady=(10, 0))

        ctk.CTkEntry(
            path_frame, textvariable=self.log_path_var,
            width=560, height=40
        ).pack(side="left", padx=10, pady=10)

        ctk.CTkButton(
            path_frame, text="파일 선택",
            width=120, height=40, command=self.select_log
        ).pack(side="left", padx=5)

        # 버튼 프레임
        btn_frame = ctk.CTkFrame(self)
        btn_frame.pack(fill="x", padx=20, pady=10)

        self.start_btn = ctk.CTkButton(
            btn_frame, text="시작",
            width=120, height=42, command=self.start_bot
        )
        self.start_btn.pack(side="left", padx=10, pady=10)

        ctk.CTkButton(
            btn_frame, text="중지",
            width=120, height=42,
            fg_color="red", hover_color="#aa0000",
            command=self.stop_bot
        ).pack(side="left", padx=10)

        ctk.CTkButton(
            btn_frame, text="설정 저장",
            width=120, height=42, command=self.save_config
        ).pack(side="right", padx=10)

        # 상태 표시
        status_frame = ctk.CTkFrame(self, fg_color="#151515")
        status_frame.pack(fill="x", padx=20, pady=10)

        self.status_label = ctk.CTkLabel(
            status_frame, text="상태: 대기중",
            text_color="#00ff88", font=("Arial", 15, "bold")
        )
        self.status_label.pack(anchor="w", padx=15, pady=12)

        # 로그창
        self.log_box = ctk.CTkTextbox(
            self, width=760, height=300,
            corner_radius=15, font=("Consolas", 13)
        )
        self.log_box.pack(padx=20, pady=20)

    # --------------------------------------------------
    # 로그 출력 (스레드 안전)
    # --------------------------------------------------
    def log(self, text: str):
        self.after(0, self._append_log, text)

    def _append_log(self, text: str):
        self.log_box.insert("end", f"{text}\n")
        self.log_box.see("end")

    # --------------------------------------------------
    # 파일 선택
    # --------------------------------------------------
    def select_log(self):
        path = filedialog.askopenfilename(
            title="latest.log 선택",
            filetypes=[("Log Files", "*.log"), ("All Files", "*.*")]
        )
        if path:
            self.log_path_var.set(path)
            self.log(f"파일 선택됨: {path}")

    # --------------------------------------------------
    # 설정 저장 / 불러오기
    # --------------------------------------------------
    def save_config(self):
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump({"log_path": self.log_path_var.get()}, f,
                      indent=4, ensure_ascii=False)
        self.log("설정 저장 완료")

    def load_config(self):
        if not config_file.exists():
            return
        try:
            with open(config_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.log_path_var.set(data.get("log_path", ""))
        except (json.JSONDecodeError, OSError):
            pass

    # --------------------------------------------------
    # 봇 시작 / 중지
    # --------------------------------------------------
    def start_bot(self):
        if self.running:
            return

        log_path = self.log_path_var.get()
        if not os.path.exists(log_path):
            self.log("latest.log 경로가 올바르지 않습니다")
            return

        self.running = True
        self.status_label.configure(text="상태: 실행중")

        thread = threading.Thread(target=self.chat_loop, daemon=True)
        thread.start()
        self.log("채팅 감지 시작")

    def stop_bot(self):
        self.running = False
        self.status_label.configure(text="상태: 중지됨")
        self.log("중지됨")

    # --------------------------------------------------
    # 채팅 감지 루프
    # --------------------------------------------------
    def chat_loop(self):
        log_path = self.log_path_var.get()

        try:
            with open(log_path, "r", encoding="utf-8") as f:
                f.seek(0, 2)  # 파일 끝으로 이동

                while self.running:
                    line = f.readline()
                    if not line:
                        time.sleep(POLL_DELAY)
                        continue

                    self._handle_line(line)

        except OSError as e:
            self.log(f"파일 읽기 오류: {e}")
            self.stop_bot()

    def _handle_line(self, line: str):
        """한 줄을 받아 VERIFY / 일반 채팅 처리."""

        # --- VERIFY 감지 ---
        # [CHAT] [VERIFY] Enter code <코드> in chat ... 형식만 처리
        m = VERIFY_PATTERN.search(line)
        if m:
            code = m.group(1)
            if code != self.last_code:
                self.last_code = code
                self.log(f"VERIFY 코드 감지: {code}")
                self._safe_type(code)
            return  # VERIFY 줄은 채팅 처리 불필요

        # --- 일반 채팅 감지 ---
        m = CHAT_PATTERN.search(line)
        if not m:
            return

        username = m.group(1)
        message  = m.group(2)

        # 트리거 규칙:
        #   JAMYUN2      → "a [내용]" 으로 채팅 시 따라쓰기
        #   TRIGGER_USER → "b [내용]" 으로 채팅 시 따라쓰기
        name_lower = username.lower()

        if name_lower == MY_NICKNAME.lower():
            trigger = "a"
        elif name_lower == TRIGGER_USER.lower():
            trigger = "b"
        else:
            return  # 관계없는 유저 무시

        parts = message.split(" ", 1)
        if parts[0] != trigger:   # 트리거 단어 불일치
            return
        if len(parts) < 2:        # 내용 없음
            return

        follow_text = parts[1].strip()
        if not follow_text:
            return

        full_text = f"<{username}> {message}"
        if full_text == self.last_chat:
            return
        self.last_chat = full_text

        self.log(f"[트리거:{trigger}] {username} → {follow_text}")
        self._safe_type(follow_text)

    def _safe_type(self, text: str):
        """예외를 잡아 로그로 출력하는 안전한 입력 함수."""
        try:
            type_text(text)
            self.log(f"입력 완료: {text}")
        except Exception as e:
            self.log(f"오류 발생: {e}")


# =========================
# 실행
# =========================
if __name__ == "__main__":
    LoginWindow().mainloop()
