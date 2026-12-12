"""
Campus Event (대학교 행사 관리 시스템) 데이터베이스 계층.

TiDB Cloud (MySQL 8.0 호환) 연결 관리, 환경변수/Streamlit Secrets 기반 설정 분리,
CRUD 및 통계 SQL 쿼리, 트랜잭션 기반 무결성 검증을 담당한다.
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Generator, Optional

import certifi
import pymysql
from dotenv import load_dotenv
from pymysql.cursors import DictCursor

# 로컬 개발용 .env 파일 로드 (존재하지 않아도 오류 없음)
load_dotenv()

PLACEHOLDER_VALUES = {
    "",
    "your-tidb-host.tidbcloud.com",
    "your-username",
    "your-password",
    "change-me",
}


class DatabaseError(Exception):
    """데이터베이스 계층 기본 예외."""


class DatabaseConfigError(DatabaseError):
    """필수 데이터베이스 연결 설정이 누락되었거나 올바르지 않을 때 발생."""


class DatabaseConnectionError(DatabaseError):
    """TiDB Cloud / MySQL 서버 연결 또는 쿼리 실행 중 통신 오류 발생."""


class DatabaseIntegrityError(DatabaseError):
    """PK/FK/UNIQUE/CHECK 등 데이터 무결성 제약조건 위반 시 발생."""


class BusinessRuleError(DatabaseError):
    """정원 초과, 모집 마감 등 업무 규칙 위반 시 발생."""


@dataclass(frozen=True)
class DBConfig:
    """데이터베이스 접속 설정 모델."""

    host: str
    port: int
    user: str
    password: str
    database: str
    ssl_verify: bool = True
    ssl_disabled: bool = False
    ssl_ca: Optional[str] = None

    @property
    def is_configured(self) -> bool:
        """임의의 예시 값이 아닌 실제 접속 정보가 설정되었는지 확인한다."""
        return (
            self.host.strip() not in PLACEHOLDER_VALUES
            and self.user.strip() not in PLACEHOLDER_VALUES
            and self.password.strip() not in PLACEHOLDER_VALUES
            and bool(self.database.strip())
        )


def _read_secret_or_env(key: str, default: str = "") -> str:
    """환경변수를 우선 조회하고, 없으면 Streamlit secrets를 조회한다."""
    env_val = os.getenv(key)
    if env_val is not None and env_val.strip() != "":
        return env_val.strip()

    try:
        import streamlit as st

        if key in st.secrets:
            return str(st.secrets[key]).strip()
        if "tidb" in st.secrets and key in st.secrets["tidb"]:
            return str(st.secrets["tidb"][key]).strip()
    except Exception:
        # Streamlit 컨텍스트 외부 실행 또는 secrets.toml 미존재 시 무시
        pass

    return default


def _parse_bool(value: str, default: bool) -> bool:
    if not value:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def load_db_config() -> DBConfig:
    """환경변수 또는 Streamlit Secrets에서 DB 접속 설정을 읽어온다."""
    host = _read_secret_or_env("DB_HOST", "")
    port_raw = _read_secret_or_env("DB_PORT", "4000")
    user = _read_secret_or_env("DB_USER", "")
    password = _read_secret_or_env("DB_PASSWORD", "")
    database = _read_secret_or_env("DB_NAME", "campus_event")
    ssl_verify = _parse_bool(_read_secret_or_env("DB_SSL_VERIFY", "true"), True)
    ssl_disabled = _parse_bool(_read_secret_or_env("DB_SSL_DISABLED", "false"), False)
    ssl_ca = _read_secret_or_env("DB_SSL_CA", "") or None

    try:
        port = int(port_raw)
    except ValueError:
        port = 4000

    return DBConfig(
        host=host,
        port=port,
        user=user,
        password=password,
        database=database,
        ssl_verify=ssl_verify,
        ssl_disabled=ssl_disabled,
        ssl_ca=ssl_ca,
    )


def is_db_configured() -> bool:
    """현재 환경에 DB 접속 정보가 설정되어 있는지 반환한다."""
    return load_db_config().is_configured


def _build_connect_kwargs(config: DBConfig, select_db: bool = True) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "host": config.host,
        "port": config.port,
        "user": config.user,
        "password": config.password,
        "charset": "utf8mb4",
        "cursorclass": DictCursor,
        "autocommit": False,
        "connect_timeout": 10,
        "read_timeout": 20,
        "write_timeout": 20,
    }
    if select_db and config.database:
        kwargs["database"] = config.database

    if not config.ssl_disabled:
        if config.ssl_verify:
            ca_path = config.ssl_ca or certifi.where()
            kwargs["ssl"] = {"ca": ca_path}
        else:
            kwargs["ssl"] = {"check_hostname": False}

    return kwargs


@contextmanager
def get_connection(select_db: bool = True) -> Generator[pymysql.connections.Connection, None, None]:
    """트랜잭션이 보장되는 PyMySQL 커넥션 컨텍스트 매니저."""
    config = load_db_config()
    if not config.is_configured:
        raise DatabaseConfigError(
            "데이터베이스 접속 정보가 설정되지 않았습니다. "
            ".env 파일 또는 Streamlit Secrets에 TiDB Cloud 접속 정보를 입력해 주세요."
        )

    conn: Optional[pymysql.connections.Connection] = None
    try:
        conn = pymysql.connect(**_build_connect_kwargs(config, select_db=select_db))
        yield conn
        conn.commit()
    except DatabaseError:
        if conn is not None:
            conn.rollback()
        raise
    except pymysql.err.IntegrityError as exc:
        if conn is not None:
            conn.rollback()
        raise DatabaseIntegrityError(_format_integrity_error(exc)) from exc
    except pymysql.err.OperationalError as exc:
        if conn is not None:
            conn.rollback()
        raise DatabaseConnectionError(f"데이터베이스 연결/실행 오류: {exc}") from exc
    except pymysql.MySQLError as exc:
        if conn is not None:
            conn.rollback()
        raise DatabaseError(f"SQL 처리 중 오류가 발생했습니다: {exc}") from exc
    finally:
        if conn is not None:
            conn.close()


def _format_integrity_error(exc: pymysql.err.IntegrityError) -> str:
    """MySQL/TiDB 무결성 예외 코드를 사용자 친화적인 메시지로 변환한다."""
    code = exc.args[0] if exc.args else None
    msg = str(exc.args[1]) if len(exc.args) > 1 else str(exc)

    if code == 1062:
        if "uq_applications_user_event" in msg:
            return "동일한 학생이 동일한 행사에 중복 신청할 수 없습니다."
        if "uq_users_student_number" in msg:
            return "이미 등록된 학번입니다."
        if "uq_users_email" in msg:
            return "이미 등록된 이메일 주소입니다."
        if "uq_categories_name" in msg:
            return "이미 존재하는 행사 분류명입니다."
        return "중복된 데이터로 인해 저장할 수 없습니다 (UNIQUE 제약조건 위반)."
    if code in (1451, 1452):
        return "참조 중인 데이터가 존재하거나 유효하지 않은 외래키(FK)입니다."
    if code == 3819:
        return "입력 값이 테이블의 CHECK 제약조건 범위를 벗어났습니다."
    return f"데이터 무결성 제약조건 위반: {msg}"


def test_connection() -> tuple[bool, str]:
    """DB 연결 상태 및 스키마 테이블 존재 여부를 점검한다."""
    config = load_db_config()
    if not config.is_configured:
        return False, "DB 접속 정보 미설정 (.env 또는 Streamlit Secrets 필요)"

    try:
        with get_connection(select_db=True) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT VERSION() AS version")
                version_row = cur.fetchone() or {}
                cur.execute(
                    """
                    SELECT COUNT(*) AS table_count
                    FROM information_schema.tables
                    WHERE table_schema = %s
                      AND table_name IN ('users', 'categories', 'events', 'applications')
                    """,
                    (config.database,),
                )
                tbl_row = cur.fetchone() or {}
                table_count = int(tbl_row.get("table_count", 0))
                version = version_row.get("version", "Unknown")
                if table_count < 4:
                    return (
                        True,
                        f"연결 성공 ({version}) / 주의: 4개 테이블 중 {table_count}개만 존재합니다. schema.sql 실행이 필요합니다.",
                    )
                return True, f"연결 정상 ({version} · DB: {config.database})"
    except DatabaseError as exc:
        return False, str(exc)


def _split_sql_statements(sql_text: str) -> list[str]:
    """주석을 제거하고 세미콜론(;) 기준으로 SQL 문장을 분리한다."""
    lines: list[str] = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("--") or stripped == "":
            continue
        lines.append(line)
    cleaned = "\n".join(lines)

    statements: list[str] = []
    current: list[str] = []
    in_single_quote = False
    escape_next = False

    for ch in cleaned:
        if escape_next:
            current.append(ch)
            escape_next = False
            continue
        if ch == "\\" and in_single_quote:
            current.append(ch)
            escape_next = True
            continue
        if ch == "'":
            in_single_quote = not in_single_quote
            current.append(ch)
            continue
        if ch == ";" and not in_single_quote:
            stmt = "".join(current).strip()
            if stmt:
                statements.append(stmt)
            current = []
        else:
            current.append(ch)

    tail = "".join(current).strip()
    if tail:
        statements.append(tail)
    return statements


def run_sql_file(file_path: str | Path) -> int:
    """schema.sql 또는 seed.sql 파일을 연결된 TiDB/MySQL에 순서대로 실행한다."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"SQL 파일을 찾을 수 없습니다: {path}")

    config = load_db_config()
    sql_text = path.read_text(encoding="utf-8")
    statements = _split_sql_statements(sql_text)

    executed = 0
    with get_connection(select_db=False) as conn:
        with conn.cursor() as cur:
            for stmt in statements:
                upper_stmt = stmt.upper().lstrip()
                # 환경변수로 지정된 DB_NAME이 schema.sql의 기본 DB명과 다를 경우 보정
                if upper_stmt.startswith("CREATE DATABASE"):
                    cur.execute(
                        f"CREATE DATABASE IF NOT EXISTS `{config.database}` "
                        "DEFAULT CHARACTER SET utf8mb4 DEFAULT COLLATE utf8mb4_unicode_ci"
                    )
                elif upper_stmt.startswith("USE "):
                    cur.execute(f"USE `{config.database}`")
                else:
                    cur.execute(stmt)
                executed += 1
    return executed


# ==============================================================================
# 1. 대시보드 및 통계 조회
# ==============================================================================


def get_dashboard_stats() -> dict[str, Any]:
    """메인 화면용 전체 행사·학생·신청 통계 및 분류별 현황을 반환한다."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COUNT(*) AS total_events,
                    COALESCE(SUM(CASE WHEN status = '모집중' THEN 1 ELSE 0 END), 0) AS recruiting_events,
                    COALESCE(SUM(CASE WHEN status = '마감' THEN 1 ELSE 0 END), 0) AS closed_events,
                    COALESCE(SUM(capacity), 0) AS total_capacity
                FROM events
                """
            )
            event_summary = cur.fetchone() or {}

            cur.execute("SELECT COUNT(*) AS total_students FROM users")
            user_summary = cur.fetchone() or {}

            cur.execute(
                """
                SELECT
                    COUNT(CASE WHEN application_status = '신청완료' THEN 1 END) AS total_applications,
                    COUNT(DISTINCT CASE WHEN application_status = '신청완료' THEN user_id END) AS active_applicants
                FROM applications
                """
            )
            app_summary = cur.fetchone() or {}

            cur.execute(
                """
                SELECT
                    c.category_name,
                    COUNT(DISTINCT e.event_id) AS event_count,
                    COUNT(a.application_id) AS applicant_count
                FROM categories c
                LEFT JOIN events e
                    ON c.category_id = e.category_id
                LEFT JOIN applications a
                    ON e.event_id = a.event_id AND a.application_status = '신청완료'
                GROUP BY c.category_id, c.category_name
                ORDER BY event_count DESC, applicant_count DESC, c.category_id ASC
                """
            )
            category_stats = cur.fetchall()

            cur.execute(
                """
                SELECT
                    e.event_id,
                    e.title,
                    c.category_name,
                    e.organizer,
                    e.location,
                    e.event_date,
                    e.capacity,
                    e.status,
                    COUNT(a.application_id) AS applicant_count,
                    GREATEST(e.capacity - COUNT(a.application_id), 0) AS remaining_seats
                FROM events e
                INNER JOIN categories c
                    ON e.category_id = c.category_id
                LEFT JOIN applications a
                    ON e.event_id = a.event_id AND a.application_status = '신청완료'
                GROUP BY
                    e.event_id, e.title, c.category_name, e.organizer,
                    e.location, e.event_date, e.capacity, e.status
                ORDER BY
                    CASE e.status WHEN '모집중' THEN 0 WHEN '마감' THEN 1 WHEN '종료' THEN 2 ELSE 3 END,
                    e.event_date ASC
                LIMIT 8
                """
            )
            recent_events = cur.fetchall()

    return {
        "total_events": int(event_summary.get("total_events") or 0),
        "recruiting_events": int(event_summary.get("recruiting_events") or 0),
        "closed_events": int(event_summary.get("closed_events") or 0),
        "total_capacity": int(event_summary.get("total_capacity") or 0),
        "total_students": int(user_summary.get("total_students") or 0),
        "total_applications": int(app_summary.get("total_applications") or 0),
        "active_applicants": int(app_summary.get("active_applicants") or 0),
        "category_stats": category_stats,
        "recent_events": recent_events,
    }


# ==============================================================================
# 2. 행사 분류 (categories) 조회
# ==============================================================================


def list_categories() -> list[dict[str, Any]]:
    """전체 행사 분류 목록을 조회한다."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT category_id, category_name, description
                FROM categories
                ORDER BY category_id ASC
                """
            )
            return list(cur.fetchall())


# ==============================================================================
# 3. 행사 (events) 검색, 조회, 등록, 수정, 삭제
# ==============================================================================


def search_events(
    keyword: Optional[str] = None,
    category_id: Optional[int] = None,
    status: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> list[dict[str, Any]]:
    """검색어, 분류, 상태, 날짜 조건에 맞는 행사와 현재 신청 인원을 조회한다."""
    conditions: list[str] = []
    params: list[Any] = []

    if keyword and keyword.strip():
        like = f"%{keyword.strip()}%"
        conditions.append(
            "(e.title LIKE %s OR e.organizer LIKE %s OR e.location LIKE %s OR COALESCE(e.description, '') LIKE %s)"
        )
        params.extend([like, like, like, like])

    if category_id is not None:
        conditions.append("e.category_id = %s")
        params.append(category_id)

    if status and status != "전체":
        conditions.append("e.status = %s")
        params.append(status)

    if start_date is not None:
        conditions.append("DATE(e.event_date) >= %s")
        params.append(start_date.isoformat())

    if end_date is not None:
        conditions.append("DATE(e.event_date) <= %s")
        params.append(end_date.isoformat())

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    query = f"""
        SELECT
            e.event_id,
            e.title,
            e.category_id,
            c.category_name,
            e.organizer,
            e.location,
            e.event_date,
            e.capacity,
            e.status,
            e.description,
            e.created_at,
            e.updated_at,
            COALESCE(app_stats.applicant_count, 0) AS applicant_count,
            GREATEST(e.capacity - COALESCE(app_stats.applicant_count, 0), 0) AS remaining_seats
        FROM events e
        INNER JOIN categories c
            ON e.category_id = c.category_id
        LEFT JOIN (
            SELECT event_id, COUNT(*) AS applicant_count
            FROM applications
            WHERE application_status = '신청완료'
            GROUP BY event_id
        ) app_stats
            ON e.event_id = app_stats.event_id
        {where_clause}
        ORDER BY e.event_date ASC, e.event_id DESC
    """

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            return list(cur.fetchall())


def get_event_by_id(event_id: int) -> Optional[dict[str, Any]]:
    """단일 행사의 상세 정보와 현재 신청 인원을 조회한다."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    e.event_id,
                    e.title,
                    e.category_id,
                    c.category_name,
                    e.organizer,
                    e.location,
                    e.event_date,
                    e.capacity,
                    e.status,
                    e.description,
                    COUNT(a.application_id) AS applicant_count
                FROM events e
                INNER JOIN categories c
                    ON e.category_id = c.category_id
                LEFT JOIN applications a
                    ON e.event_id = a.event_id AND a.application_status = '신청완료'
                WHERE e.event_id = %s
                GROUP BY
                    e.event_id, e.title, e.category_id, c.category_name,
                    e.organizer, e.location, e.event_date, e.capacity,
                    e.status, e.description
                """,
                (event_id,),
            )
            return cur.fetchone()


def create_event(
    title: str,
    category_id: int,
    organizer: str,
    location: str,
    event_date: datetime,
    capacity: int,
    status: str = "모집중",
    description: str = "",
) -> int:
    """신규 행사를 등록하고 생성된 event_id를 반환한다."""
    if not title.strip() or not organizer.strip() or not location.strip():
        raise BusinessRuleError("행사명, 주관 부서/단체, 장소는 필수 입력 항목입니다.")
    if capacity <= 0:
        raise BusinessRuleError("모집 정원은 1명 이상이어야 합니다.")

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO events (title, category_id, organizer, location, event_date, capacity, status, description)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    title.strip(),
                    category_id,
                    organizer.strip(),
                    location.strip(),
                    event_date.strftime("%Y-%m-%d %H:%M:%S"),
                    int(capacity),
                    status,
                    description.strip() or None,
                ),
            )
            return int(cur.lastrowid)


def update_event(
    event_id: int,
    title: str,
    category_id: int,
    organizer: str,
    location: str,
    event_date: datetime,
    capacity: int,
    status: str,
    description: str = "",
) -> None:
    """기존 행사 정보를 수정한다. 현재 신청 인원보다 정원을 적게 설정할 수 없다."""
    if not title.strip() or not organizer.strip() or not location.strip():
        raise BusinessRuleError("행사명, 주관 부서/단체, 장소는 필수 입력 항목입니다.")
    if capacity <= 0:
        raise BusinessRuleError("모집 정원은 1명 이상이어야 합니다.")

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT event_id FROM events WHERE event_id = %s FOR UPDATE",
                (event_id,),
            )
            if not cur.fetchone():
                raise BusinessRuleError("수정할 행사를 찾을 수 없습니다.")

            cur.execute(
                """
                SELECT COUNT(*) AS cnt
                FROM applications
                WHERE event_id = %s AND application_status = '신청완료'
                """,
                (event_id,),
            )
            current_count = int((cur.fetchone() or {}).get("cnt", 0))
            if capacity < current_count:
                raise BusinessRuleError(
                    f"현재 신청 완료된 인원({current_count}명)보다 적게 정원({capacity}명)을 변경할 수 없습니다."
                )

            cur.execute(
                """
                UPDATE events
                SET title = %s,
                    category_id = %s,
                    organizer = %s,
                    location = %s,
                    event_date = %s,
                    capacity = %s,
                    status = %s,
                    description = %s
                WHERE event_id = %s
                """,
                (
                    title.strip(),
                    category_id,
                    organizer.strip(),
                    location.strip(),
                    event_date.strftime("%Y-%m-%d %H:%M:%S"),
                    int(capacity),
                    status,
                    description.strip() or None,
                    event_id,
                ),
            )


def delete_event(event_id: int) -> int:
    """행사를 삭제하고 삭제된 행 수를 반환한다 (연결된 신청 내역은 FK CASCADE 삭제)."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM events WHERE event_id = %s", (event_id,))
            if cur.rowcount == 0:
                raise BusinessRuleError("삭제할 행사를 찾을 수 없습니다.")
            return int(cur.rowcount)


# ==============================================================================
# 4. 학생 (users) 등록 및 조회
# ==============================================================================


def list_departments() -> list[str]:
    """등록된 학생들의 학과 목록을 중복 없이 반환한다."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT DISTINCT department FROM users ORDER BY department ASC")
            return [row["department"] for row in cur.fetchall()]


def list_users(
    keyword: Optional[str] = None,
    department: Optional[str] = None,
    grade: Optional[int] = None,
) -> list[dict[str, Any]]:
    """조건별 학생 목록과 학생별 신청 행사 건수를 조회한다."""
    conditions: list[str] = []
    params: list[Any] = []

    if keyword and keyword.strip():
        like = f"%{keyword.strip()}%"
        conditions.append("(u.student_number LIKE %s OR u.name LIKE %s OR u.email LIKE %s)")
        params.extend([like, like, like])

    if department and department != "전체":
        conditions.append("u.department = %s")
        params.append(department)

    if grade is not None:
        conditions.append("u.grade = %s")
        params.append(grade)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    query = f"""
        SELECT
            u.user_id,
            u.student_number,
            u.name,
            u.department,
            u.grade,
            u.email,
            u.phone,
            u.created_at,
            COUNT(a.application_id) AS applied_event_count
        FROM users u
        LEFT JOIN applications a
            ON u.user_id = a.user_id AND a.application_status = '신청완료'
        {where_clause}
        GROUP BY
            u.user_id, u.student_number, u.name, u.department,
            u.grade, u.email, u.phone, u.created_at
        ORDER BY u.student_number ASC
    """

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            return list(cur.fetchall())


def create_user(
    student_number: str,
    name: str,
    department: str,
    grade: int,
    email: str,
    phone: str = "",
) -> int:
    """신규 학생 정보를 등록하고 생성된 user_id를 반환한다."""
    if not student_number.strip() or not name.strip() or not department.strip() or not email.strip():
        raise BusinessRuleError("학번, 이름, 학과, 이메일은 필수 입력 항목입니다.")
    if not (1 <= int(grade) <= 6):
        raise BusinessRuleError("학년은 1~6 사이여야 합니다.")

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO users (student_number, name, department, grade, email, phone)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    student_number.strip(),
                    name.strip(),
                    department.strip(),
                    int(grade),
                    email.strip(),
                    phone.strip() or None,
                ),
            )
            return int(cur.lastrowid)


# ==============================================================================
# 5. 행사 신청 (applications) 및 신청자 / 인원 현황 조회
# ==============================================================================


def apply_for_event(user_id: int, event_id: int, note: str = "") -> int:
    """
    학생이 특정 행사에 신청한다.
    - 동일 학생의 동일 행사 중복 신청 방지 (UNIQUE 제약 + 사전 검증)
    - 모집중 여부 및 잔여 정원 트랜잭션 검증 (SELECT ... FOR UPDATE)
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT user_id, name FROM users WHERE user_id = %s", (user_id,))
            user = cur.fetchone()
            if not user:
                raise BusinessRuleError("선택한 학생 정보를 찾을 수 없습니다.")

            cur.execute(
                """
                SELECT event_id, title, capacity, status
                FROM events
                WHERE event_id = %s
                FOR UPDATE
                """,
                (event_id,),
            )
            event = cur.fetchone()
            if not event:
                raise BusinessRuleError("선택한 행사를 찾을 수 없습니다.")

            if event["status"] != "모집중":
                raise BusinessRuleError(
                    f"'{event['title']}' 행사는 현재 '{event['status']}' 상태이므로 신청할 수 없습니다."
                )

            cur.execute(
                """
                SELECT application_id, application_status
                FROM applications
                WHERE user_id = %s AND event_id = %s
                """,
                (user_id, event_id),
            )
            existing = cur.fetchone()
            if existing and existing["application_status"] == "신청완료":
                raise DatabaseIntegrityError("동일한 학생이 동일한 행사에 중복 신청할 수 없습니다.")

            cur.execute(
                """
                SELECT COUNT(*) AS cnt
                FROM applications
                WHERE event_id = %s AND application_status = '신청완료'
                """,
                (event_id,),
            )
            current_count = int((cur.fetchone() or {}).get("cnt", 0))
            capacity = int(event["capacity"])

            if current_count >= capacity:
                raise BusinessRuleError("행사 모집 정원이 이미 가득 찼습니다.")

            if existing and existing["application_status"] == "취소":
                cur.execute(
                    """
                    UPDATE applications
                    SET application_status = '신청완료',
                        note = %s,
                        applied_at = CURRENT_TIMESTAMP
                    WHERE application_id = %s
                    """,
                    (note.strip() or None, existing["application_id"]),
                )
                app_id = int(existing["application_id"])
            else:
                cur.execute(
                    """
                    INSERT INTO applications (user_id, event_id, application_status, note)
                    VALUES (%s, %s, '신청완료', %s)
                    """,
                    (user_id, event_id, note.strip() or None),
                )
                app_id = int(cur.lastrowid)

            # 정원이 모두 찼으면 행사 상태를 자동으로 '마감'으로 전환
            if current_count + 1 >= capacity:
                cur.execute(
                    "UPDATE events SET status = '마감' WHERE event_id = %s AND status = '모집중'",
                    (event_id,),
                )

            return app_id


def cancel_application(application_id: int) -> None:
    """행사 신청을 취소 상태로 변경하고, 정원 마감 상태였던 모집 행사는 모집중으로 복원한다."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT application_id, event_id, application_status
                FROM applications
                WHERE application_id = %s
                FOR UPDATE
                """,
                (application_id,),
            )
            app_row = cur.fetchone()
            if not app_row:
                raise BusinessRuleError("취소할 신청 내역을 찾을 수 없습니다.")
            if app_row["application_status"] == "취소":
                raise BusinessRuleError("이미 취소된 신청 내역입니다.")

            cur.execute(
                "UPDATE applications SET application_status = '취소' WHERE application_id = %s",
                (application_id,),
            )

            event_id = app_row["event_id"]
            cur.execute(
                "SELECT capacity, status FROM events WHERE event_id = %s FOR UPDATE",
                (event_id,),
            )
            event_row = cur.fetchone()
            if event_row and event_row["status"] == "마감":
                cur.execute(
                    """
                    SELECT COUNT(*) AS cnt
                    FROM applications
                    WHERE event_id = %s AND application_status = '신청완료'
                    """,
                    (event_id,),
                )
                remaining_count = int((cur.fetchone() or {}).get("cnt", 0))
                if remaining_count < int(event_row["capacity"]):
                    cur.execute(
                        "UPDATE events SET status = '모집중' WHERE event_id = %s",
                        (event_id,),
                    )


def list_applications(
    event_id: Optional[int] = None,
    user_id: Optional[int] = None,
    status_filter: Optional[str] = None,
) -> list[dict[str, Any]]:
    """행사별 또는 학생별 신청 내역 및 신청자 상세 정보를 조회한다."""
    conditions: list[str] = []
    params: list[Any] = []

    if event_id is not None:
        conditions.append("a.event_id = %s")
        params.append(event_id)

    if user_id is not None:
        conditions.append("a.user_id = %s")
        params.append(user_id)

    if status_filter and status_filter != "전체":
        conditions.append("a.application_status = %s")
        params.append(status_filter)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    query = f"""
        SELECT
            a.application_id,
            a.application_status,
            a.note,
            a.applied_at,
            u.user_id,
            u.student_number,
            u.name AS student_name,
            u.department,
            u.grade,
            u.email,
            e.event_id,
            e.title AS event_title,
            e.event_date,
            e.status AS event_status,
            c.category_name
        FROM applications a
        INNER JOIN users u
            ON a.user_id = u.user_id
        INNER JOIN events e
            ON a.event_id = e.event_id
        INNER JOIN categories c
            ON e.category_id = c.category_id
        {where_clause}
        ORDER BY a.applied_at DESC, a.application_id DESC
    """

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            return list(cur.fetchall())


def get_event_applicant_summary(
    category_id: Optional[int] = None,
    status: Optional[str] = None,
) -> list[dict[str, Any]]:
    """행사별 정원, 신청 완료 인원, 취소 인원, 잔여석, 충원율을 집계 조회한다."""
    conditions: list[str] = []
    params: list[Any] = []

    if category_id is not None:
        conditions.append("e.category_id = %s")
        params.append(category_id)

    if status and status != "전체":
        conditions.append("e.status = %s")
        params.append(status)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    query = f"""
        SELECT
            e.event_id,
            e.title,
            c.category_name,
            e.organizer,
            e.location,
            e.event_date,
            e.capacity,
            e.status,
            COALESCE(SUM(CASE WHEN a.application_status = '신청완료' THEN 1 ELSE 0 END), 0) AS active_count,
            COALESCE(SUM(CASE WHEN a.application_status = '취소' THEN 1 ELSE 0 END), 0) AS cancelled_count,
            GREATEST(
                e.capacity - COALESCE(SUM(CASE WHEN a.application_status = '신청완료' THEN 1 ELSE 0 END), 0),
                0
            ) AS remaining_seats,
            ROUND(
                COALESCE(SUM(CASE WHEN a.application_status = '신청완료' THEN 1 ELSE 0 END), 0) * 100.0 / e.capacity,
                1
            ) AS fill_rate
        FROM events e
        INNER JOIN categories c
            ON e.category_id = c.category_id
        LEFT JOIN applications a
            ON e.event_id = a.event_id
        {where_clause}
        GROUP BY
            e.event_id, e.title, c.category_name, e.organizer,
            e.location, e.event_date, e.capacity, e.status
        ORDER BY fill_rate DESC, e.event_date ASC
    """

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            return list(cur.fetchall())
