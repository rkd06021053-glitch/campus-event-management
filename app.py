"""
Campus Event (대학교 행사 관리 시스템) Streamlit 웹 애플리케이션.

TiDB Cloud(MySQL 호환) 기반의 실제 데이터베이스 연동 CRUD 및 통계 대시보드를 제공한다.
"""

from __future__ import annotations

from datetime import date, datetime, time
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

import db

BASE_DIR = Path(__file__).resolve().parent
SCHEMA_PATH = BASE_DIR / "schema.sql"
SEED_PATH = BASE_DIR / "seed.sql"

EVENT_STATUSES = ["모집중", "마감", "종료", "취소"]


# ==============================================================================
# 페이지 설정 및 네이비/블루 디자인 스타일
# ==============================================================================

st.set_page_config(
    page_title="Campus Event | 대학교 행사 관리 시스템",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)


def apply_custom_theme() -> None:
    """네이비 & 블루 계열의 현대적인 대학 캠퍼스 웹서비스 스타일을 적용한다."""
    st.markdown(
        """
        <style>
            :root {
                --navy-900: #0F172A;
                --navy-800: #1E3A8A;
                --blue-600: #2563EB;
                --blue-500: #3B82F6;
                --blue-100: #DBEAFE;
                --blue-50: #EFF6FF;
                --slate-50: #F8FAFC;
                --slate-200: #E2E8F0;
                --slate-600: #475569;
            }

            .stApp {
                background-color: var(--slate-50);
            }

            /* 사이드바 네이비 스타일 */
            section[data-testid="stSidebar"] {
                background: linear-gradient(180deg, #0F172A 0%, #172554 100%);
                color: #F8FAFC;
            }
            section[data-testid="stSidebar"] * {
                color: #E2E8F0;
            }
            section[data-testid="stSidebar"] .stRadio label {
                background-color: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(148, 163, 184, 0.2);
                border-radius: 10px;
                padding: 8px 12px;
                margin-bottom: 6px;
                transition: all 0.2s ease;
            }
            section[data-testid="stSidebar"] .stRadio label:hover {
                background-color: rgba(59, 130, 246, 0.22);
                border-color: #60A5FA;
            }
            section[data-testid="stSidebar"] hr {
                border-color: rgba(148, 163, 184, 0.25);
            }

            /* 상단 히어로 헤더 */
            .campus-hero {
                background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 55%, #2563EB 100%);
                color: #FFFFFF;
                padding: 1.5rem 2rem;
                border-radius: 16px;
                margin-bottom: 1.4rem;
                box-shadow: 0 10px 25px rgba(15, 23, 42, 0.14);
            }
            .campus-hero-badge {
                display: inline-block;
                background: rgba(255, 255, 255, 0.16);
                border: 1px solid rgba(255, 255, 255, 0.28);
                color: #DBEAFE;
                font-size: 0.78rem;
                font-weight: 600;
                padding: 0.2rem 0.65rem;
                border-radius: 999px;
                margin-bottom: 0.55rem;
            }
            .campus-hero h1 {
                margin: 0;
                font-size: 1.75rem;
                font-weight: 700;
                letter-spacing: -0.02em;
                color: #FFFFFF;
            }
            .campus-hero p {
                margin: 0.35rem 0 0 0;
                color: #DBEAFE;
                font-size: 0.95rem;
            }

            /* KPI 메트릭 카드 */
            .kpi-card {
                background: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-top: 4px solid #2563EB;
                border-radius: 14px;
                padding: 1.05rem 1.2rem;
                box-shadow: 0 4px 12px rgba(15, 23, 42, 0.04);
                margin-bottom: 0.75rem;
            }
            .kpi-card.navy {
                border-top-color: #1E3A8A;
            }
            .kpi-label {
                font-size: 0.84rem;
                font-weight: 600;
                color: #475569;
                margin-bottom: 0.3rem;
            }
            .kpi-value {
                font-size: 1.85rem;
                font-weight: 800;
                color: #0F172A;
                line-height: 1.15;
            }
            .kpi-sub {
                font-size: 0.78rem;
                color: #2563EB;
                margin-top: 0.35rem;
                font-weight: 500;
            }

            /* 섹션 카드 및 배지 */
            .info-panel {
                background: #FFFFFF;
                border: 1px solid #DBEAFE;
                border-left: 5px solid #2563EB;
                border-radius: 12px;
                padding: 1.1rem 1.25rem;
                margin-bottom: 1rem;
            }
            .status-pill {
                display: inline-block;
                padding: 0.18rem 0.6rem;
                border-radius: 999px;
                font-size: 0.78rem;
                font-weight: 600;
            }
            .status-open { background: #DBEAFE; color: #1E40AF; }
            .status-closed { background: #FEF3C7; color: #92400E; }
            .status-done { background: #E2E8F0; color: #334155; }
            .status-cancel { background: #FEE2E2; color: #991B1B; }

            /* 기본 버튼 강조 */
            div.stButton > button[kind="primary"],
            div.stFormSubmitButton > button[kind="primary"] {
                background-color: #1E3A8A;
                border-color: #1E3A8A;
                color: #FFFFFF;
                border-radius: 8px;
                font-weight: 600;
            }
            div.stButton > button[kind="primary"]:hover,
            div.stFormSubmitButton > button[kind="primary"]:hover {
                background-color: #2563EB;
                border-color: #2563EB;
            }

            /* 탭 디자인 */
            .stTabs [data-baseweb="tab-list"] {
                gap: 8px;
            }
            .stTabs [data-baseweb="tab"] {
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-radius: 10px 10px 0 0;
                padding: 8px 16px;
                color: #334155;
                font-weight: 600;
            }
            .stTabs [aria-selected="true"] {
                background-color: #EFF6FF !important;
                border-color: #2563EB !important;
                color: #1E3A8A !important;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero(title: str, subtitle: str, badge: str = "CAMPUS EVENT MANAGEMENT") -> None:
    """상단 배너 헤더를 렌더링한다."""
    st.markdown(
        f"""
        <div class="campus-hero">
            <div class="campus-hero-badge">{badge}</div>
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, sub: str, navy: bool = False) -> None:
    """메인 대시보드용 KPI 카드를 렌더링한다."""
    cls = "kpi-card navy" if navy else "kpi-card"
    st.markdown(
        f"""
        <div class="{cls}">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            <div class="kpi-sub">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def format_dt(value: Any) -> str:
    """날짜/시간 값을 읽기 쉬운 문자열로 변환한다."""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    return str(value) if value is not None else "-"


def handle_db_exception(exc: Exception) -> None:
    """DB 계층 예외를 사용자에게 명확하게 안내한다."""
    if isinstance(exc, db.DatabaseConfigError):
        st.warning(str(exc))
    elif isinstance(exc, (db.DatabaseIntegrityError, db.BusinessRuleError)):
        st.error(str(exc))
    elif isinstance(exc, db.DatabaseConnectionError):
        st.error(f"TiDB Cloud 연결 오류: {exc}")
    else:
        st.error(f"처리 중 오류가 발생했습니다: {exc}")


# ==============================================================================
# 미연결 상태 안내 및 DB 초기화 뷰
# ==============================================================================


def render_unconfigured_guide() -> None:
    """DB 접속 정보가 아직 설정되지 않았을 때 안내 화면을 표시한다 (가짜 데이터 미사용)."""
    render_hero(
        "Campus Event · 대학교 행사 관리 시스템",
        "TiDB Cloud(MySQL 호환) 연동 대기 상태입니다. 접속 정보를 설정하면 실제 데이터베이스 기능이 활성화됩니다.",
        badge="DATABASE SETUP REQUIRED",
    )

    st.warning(
        "현재 데이터베이스 접속 정보(`DB_HOST`, `DB_USER`, `DB_PASSWORD`)가 설정되지 않았습니다. "
        "임의의 가짜 데이터를 표시하지 않고, 실제 데이터베이스 연결 후 동작하도록 설계되어 있습니다."
    )

    col1, col2 = st.columns(2)
    with col1:
        st.markdown(
            """
            <div class="info-panel">
                <h4 style="margin-top:0; color:#1E3A8A;">1. 로컬 개발 환경 설정 (.env)</h4>
                <ol style="margin-bottom:0; color:#334155;">
                    <li>프로젝트 루트의 <code>.env.example</code> 파일을 복사하여 <code>.env</code> 파일을 생성합니다.</li>
                    <li>TiDB Cloud 콘솔에서 발급받은 Host, Port(4000), User, Password를 입력합니다.</li>
                    <li><code>.env</code> 파일은 <code>.gitignore</code>에 등록되어 GitHub에 업로드되지 않습니다.</li>
                </ol>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col2:
        st.markdown(
            """
            <div class="info-panel">
                <h4 style="margin-top:0; color:#1E3A8A;">2. Streamlit Community Cloud 배포 설정</h4>
                <ol style="margin-bottom:0; color:#334155;">
                    <li>Streamlit Cloud 대시보드에서 앱의 <strong>Settings → Secrets</strong>로 이동합니다.</li>
                    <li><code>DB_HOST</code>, <code>DB_PORT</code>, <code>DB_USER</code>, <code>DB_PASSWORD</code>, <code>DB_NAME</code> 값을 TOML 형식으로 저장합니다.</li>
                    <li>연결 후 좌측 메뉴의 <strong>DB 연결 및 초기화</strong>에서 <code>schema.sql</code>과 <code>seed.sql</code>을 실행할 수 있습니다.</li>
                </ol>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with st.expander("설계된 데이터베이스 테이블 구조 미리보기 (4 Tables · 3NF)", expanded=True):
        st.markdown(
            """
            | 테이블명 | 역할 | 기본키(PK) | 외래키(FK) 및 주요 제약조건 |
            | :--- | :--- | :--- | :--- |
            | `users` | 학생 정보 | `user_id` | `UNIQUE(student_number)`, `UNIQUE(email)`, `CHECK(grade BETWEEN 1 AND 6)` |
            | `categories` | 행사 분류 | `category_id` | `UNIQUE(category_name)` |
            | `events` | 행사 정보 | `event_id` | `FK(category_id) -> categories`, `CHECK(capacity > 0)` |
            | `applications` | 행사 신청 | `application_id` | `FK(user_id) -> users`, `FK(event_id) -> events`, **`UNIQUE(user_id, event_id)`** |
            """
        )


def render_db_setup_page() -> None:
    """DB 연결 상태 확인 및 schema.sql / seed.sql 실행 관리 페이지."""
    render_hero(
        "DB 연결 및 스키마 관리",
        "TiDB Cloud 연결 상태를 점검하고 schema.sql(테이블 생성) 및 seed.sql(샘플 데이터 적재)을 실행합니다.",
        badge="TIDB CLOUD CONFIGURATION",
    )

    config = db.load_db_config()
    col_info, col_action = st.columns([1.2, 1])

    with col_info:
        st.subheader("현재 연결 설정 요약")
        if config.is_configured:
            st.success("접속 정보가 설정되어 있습니다.")
            st.json(
                {
                    "DB_HOST": config.host,
                    "DB_PORT": config.port,
                    "DB_USER": config.user,
                    "DB_NAME": config.database,
                    "DB_SSL_VERIFY": config.ssl_verify,
                    "DB_SSL_DISABLED": config.ssl_disabled,
                }
            )
        else:
            st.warning("접속 정보가 설정되지 않았습니다. `.env` 또는 Streamlit Secrets를 먼저 구성해 주세요.")

    with col_action:
        st.subheader("연결 점검 및 SQL 실행")
        if st.button("🔌 DB 연결 테스트", type="primary", use_container_width=True):
            ok, message = db.test_connection()
            if ok:
                st.success(message)
            else:
                st.error(message)

        st.divider()
        st.caption("연결이 정상 확인된 후 아래 버튼으로 테이블과 샘플 데이터를 초기화할 수 있습니다.")

        if st.button("1️⃣ schema.sql 실행 (4개 테이블 생성)", use_container_width=True):
            try:
                count = db.run_sql_file(SCHEMA_PATH)
                st.success(f"schema.sql 실행 완료 ({count}개 SQL 문 처리)")
            except Exception as exc:
                handle_db_exception(exc)

        if st.button("2️⃣ seed.sql 실행 (샘플 데이터 적재)", use_container_width=True):
            try:
                count = db.run_sql_file(SEED_PATH)
                st.success(f"seed.sql 실행 완료 ({count}개 SQL 문 처리)")
            except Exception as exc:
                handle_db_exception(exc)


# ==============================================================================
# 메뉴 1: 대시보드 (행사 현황 및 통계)
# ==============================================================================


def render_dashboard_page() -> None:
    """메인 대시보드 화면을 렌더링한다."""
    render_hero(
        "Campus Event · 대학교 행사 현황 대시보드",
        "실시간 데이터베이스 집계를 바탕으로 교내 행사 운영 현황과 학생 참여 통계를 확인합니다.",
        badge="LIVE CAMPUS ANALYTICS",
    )

    try:
        stats = db.get_dashboard_stats()
    except Exception as exc:
        handle_db_exception(exc)
        st.info("테이블이 아직 생성되지 않았다면 좌측 'DB 연결 및 초기화' 메뉴에서 schema.sql을 먼저 실행해 주세요.")
        return

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            "전체 등록 행사",
            f"{stats['total_events']:,}건",
            f"마감 {stats['closed_events']:,}건 · 총 정원 {stats['total_capacity']:,}명",
            navy=True,
        )
    with c2:
        render_kpi_card(
            "현재 모집중 행사",
            f"{stats['recruiting_events']:,}건",
            "지금 바로 신청 가능한 캠퍼스 행사",
        )
    with c3:
        render_kpi_card(
            "등록 학생 수",
            f"{stats['total_students']:,}명",
            f"행사 참여 학생 {stats['active_applicants']:,}명",
            navy=True,
        )
    with c4:
        render_kpi_card(
            "누적 신청 완료 건수",
            f"{stats['total_applications']:,}건",
            "중복 신청 방지(UNIQUE) 검증 완료",
        )

    st.markdown("<div style='height: 0.5rem'></div>", unsafe_allow_html=True)

    left_col, right_col = st.columns([1.05, 1.25])

    with left_col:
        st.subheader("분류별 행사 및 신청 인원 현황")
        cat_rows = stats["category_stats"]
        if cat_rows:
            cat_df = pd.DataFrame(cat_rows)
            cat_df["event_count"] = cat_df["event_count"].astype(int)
            cat_df["applicant_count"] = cat_df["applicant_count"].astype(int)
            chart_df = cat_df.set_index("category_name")[["event_count", "applicant_count"]].rename(
                columns={"event_count": "행사 수", "applicant_count": "신청 인원"}
            )
            st.bar_chart(chart_df, color=["#1E3A8A", "#3B82F6"], height=310)
            st.dataframe(
                cat_df.rename(
                    columns={
                        "category_name": "행사 분류",
                        "event_count": "행사 수",
                        "applicant_count": "신청 인원",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("등록된 행사 분류 데이터가 없습니다.")

    with right_col:
        st.subheader("주요 캠퍼스 행사 모집 현황")
        recent_rows = stats["recent_events"]
        if recent_rows:
            recent_df = pd.DataFrame(recent_rows)
            recent_df["일시"] = recent_df["event_date"].apply(format_dt)
            recent_df["모집현황"] = recent_df.apply(
                lambda r: f"{int(r['applicant_count'])} / {int(r['capacity'])}명", axis=1
            )
            display_df = recent_df[
                ["title", "category_name", "일시", "location", "모집현황", "remaining_seats", "status"]
            ].rename(
                columns={
                    "title": "행사명",
                    "category_name": "분류",
                    "location": "장소",
                    "remaining_seats": "잔여석",
                    "status": "상태",
                }
            )
            st.dataframe(display_df, use_container_width=True, hide_index=True, height=430)
        else:
            st.info("등록된 행사 데이터가 없습니다.")


# ==============================================================================
# 메뉴 2: 행사 검색, 등록, 수정, 삭제
# ==============================================================================


def render_events_page() -> None:
    """행사 검색/조회, 신규 등록, 정보 수정, 삭제(확인 포함) 페이지를 렌더링한다."""
    render_hero(
        "행사 조회 및 관리",
        "교내 행사를 조건별로 검색하고 신규 행사를 등록하거나 기존 행사 정보를 수정·삭제합니다.",
        badge="EVENT CRUD MANAGEMENT",
    )

    try:
        categories = db.list_categories()
    except Exception as exc:
        handle_db_exception(exc)
        return

    if not categories:
        st.warning("행사 분류(categories) 데이터가 비어 있습니다. seed.sql을 먼저 실행해 주세요.")
        return

    cat_name_to_id = {c["category_name"]: c["category_id"] for c in categories}
    cat_id_to_name = {c["category_id"]: c["category_name"] for c in categories}

    tab_search, tab_create, tab_edit, tab_delete = st.tabs(
        ["🔍 행사 검색 및 조회", "➕ 행사 신규 등록", "✏️ 행사 정보 수정", "🗑️ 행사 삭제"]
    )

    # --- 1) 행사 검색 및 조건별 조회 ---
    with tab_search:
        with st.container():
            f1, f2, f3, f4 = st.columns([1.8, 1.1, 0.9, 1.3])
            with f1:
                keyword = st.text_input(
                    "검색어 (행사명, 주관, 장소, 설명)",
                    placeholder="예: 해커톤, 공학관, 특강",
                    key="event_search_keyword",
                )
            with f2:
                selected_cat_label = st.selectbox(
                    "행사 분류",
                    ["전체"] + list(cat_name_to_id.keys()),
                    key="event_search_category",
                )
            with f3:
                selected_status = st.selectbox(
                    "진행 상태",
                    ["전체"] + EVENT_STATUSES,
                    key="event_search_status",
                )
            with f4:
                use_date_filter = st.checkbox("행사 기간 필터 적용", key="event_use_date_filter")
                if use_date_filter:
                    d_col1, d_col2 = st.columns(2)
                    start_d = d_col1.date_input("시작일", value=date(2026, 11, 1), key="event_start_date")
                    end_d = d_col2.date_input("종료일", value=date(2027, 3, 1), key="event_end_date")
                else:
                    start_d, end_d = None, None

        try:
            events = db.search_events(
                keyword=keyword,
                category_id=None if selected_cat_label == "전체" else cat_name_to_id[selected_cat_label],
                status=selected_status,
                start_date=start_d,
                end_date=end_d,
            )
            st.caption(f"조회 결과: 총 **{len(events)}건**의 행사가 검색되었습니다.")
            if events:
                df = pd.DataFrame(events)
                df["행사일시"] = df["event_date"].apply(format_dt)
                df["신청/정원"] = df.apply(
                    lambda r: f"{int(r['applicant_count'])} / {int(r['capacity'])}명", axis=1
                )
                view_df = df[
                    [
                        "event_id",
                        "title",
                        "category_name",
                        "organizer",
                        "location",
                        "행사일시",
                        "신청/정원",
                        "remaining_seats",
                        "status",
                    ]
                ].rename(
                    columns={
                        "event_id": "ID",
                        "title": "행사명",
                        "category_name": "분류",
                        "organizer": "주관",
                        "location": "장소",
                        "remaining_seats": "잔여석",
                        "status": "상태",
                    }
                )
                st.dataframe(view_df, use_container_width=True, hide_index=True)

                with st.expander("행사 상세 설명 보기"):
                    selected_detail_id = st.selectbox(
                        "상세 내용을 볼 행사 선택",
                        options=[e["event_id"] for e in events],
                        format_func=lambda eid: next(
                            f"[{e['event_id']}] {e['title']} ({format_dt(e['event_date'])})"
                            for e in events
                            if e["event_id"] == eid
                        ),
                        key="event_detail_select",
                    )
                    detail = next(e for e in events if e["event_id"] == selected_detail_id)
                    st.markdown(f"**행사명:** {detail['title']}")
                    st.markdown(
                        f"**분류:** {detail['category_name']} | **주관:** {detail['organizer']} | "
                        f"**장소:** {detail['location']} | **일시:** {format_dt(detail['event_date'])}"
                    )
                    st.markdown(
                        f"**상태:** {detail['status']} | **신청 현황:** {detail['applicant_count']} / {detail['capacity']}명 "
                        f"(잔여 {detail['remaining_seats']}석)"
                    )
                    st.info(detail["description"] or "등록된 상세 설명이 없습니다.")
            else:
                st.info("조건에 일치하는 행사가 없습니다.")
        except Exception as exc:
            handle_db_exception(exc)

    # --- 2) 행사 신규 등록 ---
    with tab_create:
        st.subheader("신규 행사 등록")
        with st.form("create_event_form", clear_on_submit=True):
            c_left, c_right = st.columns(2)
            with c_left:
                new_title = st.text_input("행사명 *", placeholder="예: 2027 봄학기 데이터베이스 워크숍")
                new_cat = st.selectbox("행사 분류 *", options=list(cat_name_to_id.keys()))
                new_organizer = st.text_input("주관 부서 / 단체 *", placeholder="예: 컴퓨터공학과 학생회")
                new_location = st.text_input("장소 *", placeholder="예: 공학관 201호")
            with c_right:
                new_date = st.date_input("행사 날짜 *", value=date(2027, 1, 20))
                new_time = st.time_input("시작 시각 *", value=time(14, 0))
                new_capacity = st.number_input("모집 정원(명) *", min_value=1, max_value=5000, value=50, step=5)
                new_status = st.selectbox("초기 상태 *", options=EVENT_STATUSES, index=0)

            new_desc = st.text_area("행사 소개", placeholder="행사 대상, 준비물, 주요 프로그램 등을 입력하세요.")
            submitted = st.form_submit_button("행사 등록하기", type="primary")

        if submitted:
            try:
                event_dt = datetime.combine(new_date, new_time)
                created_id = db.create_event(
                    title=new_title,
                    category_id=cat_name_to_id[new_cat],
                    organizer=new_organizer,
                    location=new_location,
                    event_date=event_dt,
                    capacity=int(new_capacity),
                    status=new_status,
                    description=new_desc,
                )
                st.success(f"행사가 성공적으로 등록되었습니다. (행사 ID: {created_id})")
                st.rerun()
            except Exception as exc:
                handle_db_exception(exc)

    # --- 3) 행사 정보 수정 ---
    with tab_edit:
        st.subheader("행사 정보 수정")
        try:
            all_events = db.search_events()
        except Exception as exc:
            handle_db_exception(exc)
            all_events = []

        if not all_events:
            st.info("수정할 수 있는 행사가 없습니다.")
        else:
            selected_edit_id = st.selectbox(
                "수정할 행사 선택",
                options=[e["event_id"] for e in all_events],
                format_func=lambda eid: next(
                    f"[{e['event_id']}] {e['title']} ({e['status']} · {e['applicant_count']}/{e['capacity']}명)"
                    for e in all_events
                    if e["event_id"] == eid
                ),
                key="edit_event_selector",
            )
            target = next(e for e in all_events if e["event_id"] == selected_edit_id)
            target_dt = (
                target["event_date"]
                if isinstance(target["event_date"], datetime)
                else datetime.strptime(str(target["event_date"]), "%Y-%m-%d %H:%M:%S")
            )

            with st.form(f"edit_event_form_{selected_edit_id}"):
                e_left, e_right = st.columns(2)
                with e_left:
                    edit_title = st.text_input("행사명 *", value=target["title"])
                    current_cat_name = cat_id_to_name.get(target["category_id"], list(cat_name_to_id.keys())[0])
                    cat_options = list(cat_name_to_id.keys())
                    edit_cat = st.selectbox(
                        "행사 분류 *",
                        options=cat_options,
                        index=cat_options.index(current_cat_name),
                    )
                    edit_organizer = st.text_input("주관 부서 / 단체 *", value=target["organizer"])
                    edit_location = st.text_input("장소 *", value=target["location"])
                with e_right:
                    edit_date = st.date_input("행사 날짜 *", value=target_dt.date())
                    edit_time = st.time_input("시작 시각 *", value=target_dt.time())
                    edit_capacity = st.number_input(
                        f"모집 정원(명) * (현재 신청완료 {target['applicant_count']}명)",
                        min_value=1,
                        max_value=5000,
                        value=int(target["capacity"]),
                        step=1,
                    )
                    edit_status = st.selectbox(
                        "진행 상태 *",
                        options=EVENT_STATUSES,
                        index=EVENT_STATUSES.index(target["status"]) if target["status"] in EVENT_STATUSES else 0,
                    )
                edit_desc = st.text_area("행사 소개", value=target["description"] or "")
                save_clicked = st.form_submit_button("변경사항 저장", type="primary")

            if save_clicked:
                try:
                    db.update_event(
                        event_id=selected_edit_id,
                        title=edit_title,
                        category_id=cat_name_to_id[edit_cat],
                        organizer=edit_organizer,
                        location=edit_location,
                        event_date=datetime.combine(edit_date, edit_time),
                        capacity=int(edit_capacity),
                        status=edit_status,
                        description=edit_desc,
                    )
                    st.success(f"[{selected_edit_id}] '{edit_title}' 행사 정보가 수정되었습니다.")
                    st.rerun()
                except Exception as exc:
                    handle_db_exception(exc)

    # --- 4) 행사 삭제 및 삭제 확인 ---
    with tab_delete:
        st.subheader("행사 삭제")
        try:
            deletable_events = db.search_events()
        except Exception as exc:
            handle_db_exception(exc)
            deletable_events = []

        if not deletable_events:
            st.info("삭제할 수 있는 행사가 없습니다.")
        else:
            del_id = st.selectbox(
                "삭제할 행사 선택",
                options=[e["event_id"] for e in deletable_events],
                format_func=lambda eid: next(
                    f"[{e['event_id']}] {e['title']} ({format_dt(e['event_date'])})"
                    for e in deletable_events
                    if e["event_id"] == eid
                ),
                key="delete_event_selector",
            )
            del_target = next(e for e in deletable_events if e["event_id"] == del_id)

            st.warning(
                f"선택한 행사: **[{del_target['event_id']}] {del_target['title']}**\n\n"
                f"- 일시/장소: {format_dt(del_target['event_date'])} · {del_target['location']}\n"
                f"- 현재 신청 완료 인원: **{del_target['applicant_count']}명**\n\n"
                "행사를 삭제하면 외래키(`ON DELETE CASCADE`) 설정에 의해 해당 행사에 연결된 신청 내역도 함께 삭제되며 복구할 수 없습니다."
            )
            confirm_delete = st.checkbox(
                f"위 내용을 확인했으며 [{del_target['event_id']}] '{del_target['title']}' 행사를 영구 삭제합니다.",
                key=f"confirm_del_{del_id}",
            )
            if st.button("영구 삭제 실행", type="primary", disabled=not confirm_delete):
                try:
                    db.delete_event(del_id)
                    st.success(f"[{del_id}] '{del_target['title']}' 행사가 삭제되었습니다.")
                    st.rerun()
                except Exception as exc:
                    handle_db_exception(exc)


# ==============================================================================
# 메뉴 3: 학생 정보 등록 및 조회
# ==============================================================================


def render_users_page() -> None:
    """학생 정보 조회 및 신규 학생 등록 화면을 렌더링한다."""
    render_hero(
        "학생 정보 관리",
        "캠퍼스 행사에 참여하는 학생 정보를 등록하고 학과·학년·검색어별로 조회합니다.",
        badge="STUDENT DIRECTORY",
    )

    tab_list, tab_register = st.tabs(["👥 학생 정보 조회", "➕ 학생 신규 등록"])

    with tab_list:
        try:
            departments = db.list_departments()
        except Exception as exc:
            handle_db_exception(exc)
            departments = []

        c1, c2, c3 = st.columns([1.8, 1.2, 0.8])
        with c1:
            user_keyword = st.text_input("검색어 (학번, 이름, 이메일)", placeholder="예: 20230101, 김민준", key="user_kw")
        with c2:
            selected_dept = st.selectbox("학과 필터", ["전체"] + departments, key="user_dept")
        with c3:
            selected_grade = st.selectbox("학년 필터", ["전체", 1, 2, 3, 4, 5, 6], key="user_grade")

        try:
            users = db.list_users(
                keyword=user_keyword,
                department=selected_dept,
                grade=None if selected_grade == "전체" else int(selected_grade),
            )
            st.caption(f"조회 결과: 총 **{len(users)}명**의 학생이 조회되었습니다.")
            if users:
                df = pd.DataFrame(users)
                view_df = df[
                    [
                        "user_id",
                        "student_number",
                        "name",
                        "department",
                        "grade",
                        "email",
                        "phone",
                        "applied_event_count",
                    ]
                ].rename(
                    columns={
                        "user_id": "ID",
                        "student_number": "학번",
                        "name": "이름",
                        "department": "학과",
                        "grade": "학년",
                        "email": "이메일",
                        "phone": "연락처",
                        "applied_event_count": "신청 행사 수",
                    }
                )
                st.dataframe(view_df, use_container_width=True, hide_index=True)

                with st.expander("특정 학생의 행사 신청 내역 확인"):
                    sel_uid = st.selectbox(
                        "학생 선택",
                        options=[u["user_id"] for u in users],
                        format_func=lambda uid: next(
                            f"{u['student_number']} · {u['name']} ({u['department']} {u['grade']}학년)"
                            for u in users
                            if u["user_id"] == uid
                        ),
                        key="student_history_select",
                    )
                    student_apps = db.list_applications(user_id=sel_uid)
                    if student_apps:
                        app_df = pd.DataFrame(student_apps)
                        app_df["행사일시"] = app_df["event_date"].apply(format_dt)
                        app_df["신청일시"] = app_df["applied_at"].apply(format_dt)
                        st.dataframe(
                            app_df[
                                ["event_title", "category_name", "행사일시", "application_status", "신청일시", "note"]
                            ].rename(
                                columns={
                                    "event_title": "행사명",
                                    "category_name": "분류",
                                    "application_status": "신청상태",
                                    "note": "메모",
                                }
                            ),
                            use_container_width=True,
                            hide_index=True,
                        )
                    else:
                        st.info("이 학생은 아직 신청한 행사가 없습니다.")
            else:
                st.info("조건에 해당하는 학생이 없습니다.")
        except Exception as exc:
            handle_db_exception(exc)

    with tab_register:
        st.subheader("신규 학생 등록")
        with st.form("create_user_form", clear_on_submit=True):
            u_left, u_right = st.columns(2)
            with u_left:
                s_num = st.text_input("학번 *", placeholder="예: 20261501")
                s_name = st.text_input("이름 *", placeholder="예: 홍길동")
                s_dept = st.text_input("학과 *", placeholder="예: 컴퓨터공학과")
            with u_right:
                s_grade = st.selectbox("학년 *", options=[1, 2, 3, 4, 5, 6], index=0)
                s_email = st.text_input("학교 이메일 *", placeholder="예: gildong@campus.ac.kr")
                s_phone = st.text_input("연락처 (선택)", placeholder="예: 010-1234-5678")

            submitted = st.form_submit_button("학생 등록하기", type="primary")

        if submitted:
            try:
                created_uid = db.create_user(
                    student_number=s_num,
                    name=s_name,
                    department=s_dept,
                    grade=int(s_grade),
                    email=s_email,
                    phone=s_phone,
                )
                st.success(f"학생 정보가 등록되었습니다. (학생 ID: {created_uid})")
                st.rerun()
            except Exception as exc:
                handle_db_exception(exc)


# ==============================================================================
# 메뉴 4: 행사 신청, 신청자 조회, 행사별 신청 인원 확인
# ==============================================================================


def render_applications_page() -> None:
    """행사 신청, 신청자 목록 조회/취소, 행사별 정원 대비 신청 인원 현황을 렌더링한다."""
    render_hero(
        "행사 신청 및 인원 현황",
        "학생의 행사 참가 신청을 처리하고(중복·정원 초과 방지), 행사별 신청자 및 충원 현황을 확인합니다.",
        badge="APPLICATIONS & CAPACITY",
    )

    tab_apply, tab_applicants, tab_summary = st.tabs(
        ["📝 행사 신청하기", "📋 신청자 조회 및 관리", "📊 행사별 신청 인원 확인"]
    )

    # --- 1) 행사 신청하기 ---
    with tab_apply:
        st.subheader("학생 행사 신청")
        try:
            users = db.list_users()
            open_events = db.search_events(status="모집중")
        except Exception as exc:
            handle_db_exception(exc)
            users, open_events = [], []

        if not users:
            st.warning("등록된 학생이 없습니다. '학생 관리' 메뉴에서 먼저 학생을 등록해 주세요.")
        elif not open_events:
            st.info("현재 '모집중' 상태인 행사가 없습니다.")
        else:
            with st.form("apply_event_form", clear_on_submit=True):
                sel_user_id = st.selectbox(
                    "신청 학생 선택 *",
                    options=[u["user_id"] for u in users],
                    format_func=lambda uid: next(
                        f"{u['student_number']} · {u['name']} ({u['department']} {u['grade']}학년)"
                        for u in users
                        if u["user_id"] == uid
                    ),
                )
                sel_event_id = st.selectbox(
                    "신청할 행사 선택 (모집중) *",
                    options=[e["event_id"] for e in open_events],
                    format_func=lambda eid: next(
                        f"[{e['category_name']}] {e['title']} · {format_dt(e['event_date'])} "
                        f"(신청 {e['applicant_count']}/{e['capacity']}명 · 잔여 {e['remaining_seats']}석)"
                        for e in open_events
                        if e["event_id"] == eid
                    ),
                )
                app_note = st.text_input("신청 메모 / 지원 동기 (선택)", placeholder="예: 팀 프로젝트 백엔드 파트로 참여 희망")
                apply_btn = st.form_submit_button("행사 신청 완료하기", type="primary")

            if apply_btn:
                try:
                    app_id = db.apply_for_event(user_id=sel_user_id, event_id=sel_event_id, note=app_note)
                    st.success(f"행사 신청이 정상 처리되었습니다. (신청 ID: {app_id})")
                    st.rerun()
                except Exception as exc:
                    handle_db_exception(exc)

            st.caption("동일한 학생이 동일한 행사에 중복 신청할 경우 DB의 UNIQUE(user_id, event_id) 제약조건으로 차단됩니다.")

    # --- 2) 신청자 조회 및 취소 ---
    with tab_applicants:
        st.subheader("신청자 조회 및 신청 취소")
        try:
            all_events = db.search_events()
            all_users = db.list_users()
        except Exception as exc:
            handle_db_exception(exc)
            all_events, all_users = [], []

        f1, f2, f3 = st.columns([1.4, 1.2, 0.8])
        with f1:
            event_options = [None] + [e["event_id"] for e in all_events]
            filter_event_id = st.selectbox(
                "행사별 필터",
                options=event_options,
                format_func=lambda eid: "전체 행사"
                if eid is None
                else next(f"[{e['event_id']}] {e['title']}" for e in all_events if e["event_id"] == eid),
                key="app_filter_event",
            )
        with f2:
            user_options = [None] + [u["user_id"] for u in all_users]
            filter_user_id = st.selectbox(
                "학생별 필터",
                options=user_options,
                format_func=lambda uid: "전체 학생"
                if uid is None
                else next(f"{u['student_number']} · {u['name']}" for u in all_users if u["user_id"] == uid),
                key="app_filter_user",
            )
        with f3:
            filter_status = st.selectbox("신청 상태", ["전체", "신청완료", "취소"], key="app_filter_status")

        try:
            apps = db.list_applications(
                event_id=filter_event_id,
                user_id=filter_user_id,
                status_filter=filter_status,
            )
            st.caption(f"조회 결과: 총 **{len(apps)}건**의 신청 내역이 있습니다.")
            if apps:
                app_df = pd.DataFrame(apps)
                app_df["신청일시"] = app_df["applied_at"].apply(format_dt)
                app_df["행사일시"] = app_df["event_date"].apply(format_dt)
                st.dataframe(
                    app_df[
                        [
                            "application_id",
                            "event_title",
                            "category_name",
                            "student_number",
                            "student_name",
                            "department",
                            "grade",
                            "application_status",
                            "신청일시",
                            "note",
                        ]
                    ].rename(
                        columns={
                            "application_id": "신청ID",
                            "event_title": "행사명",
                            "category_name": "분류",
                            "student_number": "학번",
                            "student_name": "학생명",
                            "department": "학과",
                            "grade": "학년",
                            "application_status": "신청상태",
                            "note": "메모",
                        }
                    ),
                    use_container_width=True,
                    hide_index=True,
                )

                active_apps = [a for a in apps if a["application_status"] == "신청완료"]
                if active_apps:
                    with st.expander("신청 취소 처리"):
                        cancel_id = st.selectbox(
                            "취소할 신청 내역 선택",
                            options=[a["application_id"] for a in active_apps],
                            format_func=lambda aid: next(
                                f"[신청ID {a['application_id']}] {a['student_name']}({a['student_number']}) - {a['event_title']}"
                                for a in active_apps
                                if a["application_id"] == aid
                            ),
                            key="cancel_app_select",
                        )
                        if st.button("선택한 신청 취소하기", type="primary"):
                            try:
                                db.cancel_application(cancel_id)
                                st.success(f"신청 ID {cancel_id}건이 취소 처리되었습니다.")
                                st.rerun()
                            except Exception as exc:
                                handle_db_exception(exc)
            else:
                st.info("조건에 맞는 신청 내역이 없습니다.")
        except Exception as exc:
            handle_db_exception(exc)

    # --- 3) 행사별 신청 인원 확인 ---
    with tab_summary:
        st.subheader("행사별 정원 및 신청 인원 집계")
        try:
            categories = db.list_categories()
        except Exception as exc:
            handle_db_exception(exc)
            categories = []

        cat_map = {c["category_name"]: c["category_id"] for c in categories}
        s_col1, s_col2 = st.columns(2)
        with s_col1:
            sum_cat = st.selectbox("분류 필터", ["전체"] + list(cat_map.keys()), key="summary_cat")
        with s_col2:
            sum_status = st.selectbox("행사 상태 필터", ["전체"] + EVENT_STATUSES, key="summary_status")

        try:
            summary_rows = db.get_event_applicant_summary(
                category_id=None if sum_cat == "전체" else cat_map[sum_cat],
                status=sum_status,
            )
            if summary_rows:
                sum_df = pd.DataFrame(summary_rows)
                sum_df["행사일시"] = sum_df["event_date"].apply(format_dt)
                sum_df["fill_rate"] = sum_df["fill_rate"].astype(float)

                m1, m2, m3 = st.columns(3)
                m1.metric("조회 행사 수", f"{len(sum_df)}건")
                m2.metric("총 신청 완료 인원", f"{int(sum_df['active_count'].sum()):,}명")
                m3.metric("총 잔여 좌석", f"{int(sum_df['remaining_seats'].sum()):,}석")

                display_sum = sum_df[
                    [
                        "event_id",
                        "title",
                        "category_name",
                        "행사일시",
                        "capacity",
                        "active_count",
                        "cancelled_count",
                        "remaining_seats",
                        "fill_rate",
                        "status",
                    ]
                ].rename(
                    columns={
                        "event_id": "ID",
                        "title": "행사명",
                        "category_name": "분류",
                        "capacity": "정원",
                        "active_count": "신청인원",
                        "cancelled_count": "취소인원",
                        "remaining_seats": "잔여석",
                        "fill_rate": "충원율(%)",
                        "status": "상태",
                    }
                )
                st.dataframe(
                    display_sum,
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "충원율(%)": st.column_config.ProgressColumn(
                            "충원율(%)",
                            format="%.1f%%",
                            min_value=0,
                            max_value=100,
                        )
                    },
                )
            else:
                st.info("집계할 행사 데이터가 없습니다.")
        except Exception as exc:
            handle_db_exception(exc)


# ==============================================================================
# 사이드바 및 라우팅
# ==============================================================================


def main() -> None:
    apply_custom_theme()

    with st.sidebar:
        st.markdown("## 🎓 Campus Event")
        st.caption("대학교 행사 관리 시스템 · TiDB Cloud")
        st.divider()

        menu = st.radio(
            "메뉴 이동",
            [
                "📊 대시보드 (행사 현황)",
                "📅 행사 조회 및 관리",
                "👨‍🎓 학생 관리",
                "📝 행사 신청 및 인원 현황",
                "⚙️ DB 연결 및 초기화",
            ],
            label_visibility="collapsed",
        )

        st.divider()
        st.markdown("**데이터베이스 상태**")
        if db.is_db_configured():
            ok, status_msg = db.test_connection()
            if ok:
                st.success(status_msg)
            else:
                st.error(status_msg)
        else:
            st.warning("DB 접속 정보 미설정")
            st.caption("`.env` 또는 Streamlit Secrets에 TiDB Cloud 연결 정보를 입력하세요.")

    if not db.is_db_configured() and menu != "⚙️ DB 연결 및 초기화":
        render_unconfigured_guide()
        return

    if menu == "📊 대시보드 (행사 현황)":
        render_dashboard_page()
    elif menu == "📅 행사 조회 및 관리":
        render_events_page()
    elif menu == "👨‍🎓 학생 관리":
        render_users_page()
    elif menu == "📝 행사 신청 및 인원 현황":
        render_applications_page()
    elif menu == "⚙️ DB 연결 및 초기화":
        render_db_setup_page()


if __name__ == "__main__":
    main()
