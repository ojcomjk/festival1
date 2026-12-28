# 학교축제 방문자 사전 등록 앱
# 등록 내용은 구글시트에 저장되고, 방문자 화면에는 QR코드가 나타납니다.

import io
import re
import secrets as random_code
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
import segno
import streamlit as st

# ───────── 1. 우리 학교에 맞게 바꾸는 곳 ─────────
FESTIVAL_NAME = "학교축제 방문자 사전 등록"
PURPOSES = ["축제 관람", "학생·교직원 가족", "학교 관계자", "초청 및 업무", "공연", "기타"]
KEEP_PERIOD = "축제 종료 후 7일 이내 삭제"  # 개인정보 보관 기간
# ─────────────────────────────────────────────


# ───────── 2. 구글시트에 저장하기 ─────────
def save_visitor(visitor):
    answer = requests.post(
        st.secrets["script_url"],
        json={"key": st.secrets["script_key"], **visitor},
        timeout=40,
    )
    answer.raise_for_status()
    result = answer.json()
    if not result.get("ok"):
        raise RuntimeError(result.get("error"))


# ───────── 3. QR코드 만들기 ─────────
def make_qr(visitor):
    # 학번과 연락처는 다른 사람이 QR을 찍어 볼 수 있어서 넣지 않음
    text = "\n".join(
        f"{name}: {visitor[name]}"
        for name in ["접수번호", "학교", "이름", "방문목적", "등록상태"]
    )
    image = io.BytesIO()
    segno.make(text, encoding="utf-8", micro=False).save(image, kind="png", scale=8)
    return image.getvalue()


# ───────── 4. 연락처 확인하기 ─────────
def clean_phone(phone):
    digits = re.sub(r"[\s\-.]", "", phone)
    found = re.fullmatch(r"(02|0[0-9]{2})([0-9]{3,4})([0-9]{4})", digits)
    return "-".join(found.groups()) if found else None


# ───────── 5. 등록 화면 ─────────
def show_form():
    with st.form("visit"):
        school = st.text_input("학교 (또는 소속) *", max_chars=50)
        student_id = st.text_input("학번 (없으면 비워 두세요)", max_chars=20)
        name = st.text_input("이름 *", max_chars=30)
        phone = st.text_input("연락처 *", placeholder="010-1234-5678", max_chars=20)
        purpose = st.selectbox("방문 목적 *", PURPOSES, index=None, placeholder="선택하세요")

        st.markdown(
            "**개인정보 수집·이용 안내**\n"
            "- 목적: 축제 방문자 확인 및 안내\n"
            "- 항목: 학교, 학번, 이름, 연락처, 방문 목적\n"
            f"- 보관 기간: {KEEP_PERIOD}\n"
            "- 동의하지 않을 수 있으며, 이 경우 사전 등록을 할 수 없습니다."
        )
        agree = st.checkbox("위 내용에 동의합니다. (만 14세 미만은 보호자가 동의해 주세요) *")
        submitted = st.form_submit_button("등록하기", type="primary")

    if not submitted:
        return

    school, name, good_phone = school.strip(), name.strip(), clean_phone(phone)
    if not (school and name and purpose):
        st.error("학교, 이름, 방문 목적을 모두 입력해 주세요.")
    elif not good_phone:
        st.error("연락처를 확인해 주세요. 예: 010-1234-5678")
    elif not agree:
        st.error("개인정보 수집·이용에 동의해 주세요.")
    else:
        # 저장에 실패해 다시 눌러도 같은 번호를 써서 중복 등록을 막음
        number = st.session_state.setdefault("number", random_code.token_hex(4).upper())
        visitor = {
            "접수번호": number,
            "등록시간": datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S"),
            "학교": school,
            "학번": student_id.strip(),
            "이름": name,
            "연락처": good_phone,
            "방문목적": purpose,
            "등록상태": "등록완료",
        }
        try:
            with st.spinner("등록하는 중입니다..."):
                save_visitor(visitor)
        except Exception as error:
            print("저장 오류:", type(error).__name__)  # Streamlit 로그에 남음
            if isinstance(error, RuntimeError):
                print("구글시트 응답:", error)
            st.error("저장하지 못했습니다. 잠시 후 등록하기를 다시 눌러 주세요.")
            return
        st.session_state["visitor"] = visitor
        st.rerun()


# ───────── 6. 등록완료 화면 (QR코드) ─────────
def show_pass(visitor):
    st.success("등록완료! 입장할 때 아래 QR코드를 보여 주세요.")
    qr = make_qr(visitor)
    st.image(qr, width=300)
    st.subheader(f"접수번호 {visitor['접수번호']}")
    st.text(f"{visitor['학교']} / {visitor['이름']} / {visitor['방문목적']}")
    st.download_button("QR코드 저장하기", qr, f"QR_{visitor['접수번호']}.png", "image/png")
    st.caption("화면을 닫으면 다시 볼 수 없으니 저장하거나 캡처해 두세요.")
    if st.button("다른 사람 등록하기"):
        st.session_state.clear()
        st.rerun()


# ───────── 7. 앱 시작 ─────────
st.set_page_config(page_title=FESTIVAL_NAME, page_icon="🎉")
st.title(f"🎉 {FESTIVAL_NAME}")

if "visitor" in st.session_state:
    show_pass(st.session_state["visitor"])
else:
    show_form()
