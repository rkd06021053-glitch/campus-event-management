# Campus Event (대학교 행사 관리 시스템)

TiDB Cloud(MySQL 호환 클라우드 데이터베이스)와 Python Streamlit을 기반으로 개발한 **대학교 행사 관리 웹 응용시스템**입니다.  
교내 다양한 행사의 등록·검색·수정·삭제부터 학생 정보 관리, 중복 신청 방지 및 정원 기반 행사 신청, 행사별 신청 인원 집계까지 실제 데이터베이스 트랜잭션으로 처리합니다.

---

## 1. 기술 스택 및 아키텍처

- **Frontend / Web App**: Python, Streamlit (네이비·블루 계열 캠퍼스 UI)
- **Database**: TiDB Cloud (MySQL 8.0 호환 분산 SQL 데이터베이스)
- **DB Driver**: `PyMySQL` + `cryptography` + `certifi` (TLS/SSL 암호화 연결)
- **Config / Secrets**: `python-dotenv` (`.env`) 및 Streamlit Community Cloud `st.secrets`
- **Deployment Target**: GitHub + Streamlit Community Cloud

---

## 2. 데이터베이스 설계 (4개 테이블 · 3NF 정규화)

### 테이블 구성 및 관계

```text
categories (1) ──────< (N) events (1) ──────< (N) applications (N) >────── (1) users
```

1. **`users` (학생 정보)**
   - **PK**: `user_id`
   - **주요 컬럼**: `student_number` (`UNIQUE`), `name`, `department`, `grade` (`CHECK 1..6`), `email` (`UNIQUE`), `phone`, `created_at`
2. **`categories` (행사 분류)**
   - **PK**: `category_id`
   - **주요 컬럼**: `category_name` (`UNIQUE`), `description`, `created_at`
3. **`events` (행사 정보)**
   - **PK**: `event_id`
   - **FK**: `category_id` → `categories(category_id)` (`ON UPDATE CASCADE ON DELETE RESTRICT`)
   - **주요 컬럼**: `title`, `organizer`, `location`, `event_date`, `capacity` (`CHECK > 0`), `status` (`모집중`/`마감`/`종료`/`취소`), `description`, `created_at`, `updated_at`
4. **`applications` (행사 신청 정보)**
   - **PK**: `application_id`
   - **FK**:
     - `user_id` → `users(user_id)` (`ON UPDATE CASCADE ON DELETE CASCADE`)
     - `event_id` → `events(event_id)` (`ON UPDATE CASCADE ON DELETE CASCADE`)
   - **중복 신청 방지 제약조건**: `CONSTRAINT uq_applications_user_event UNIQUE (user_id, event_id)`
   - **주요 컬럼**: `application_status` (`신청완료`/`취소`), `note`, `applied_at`

### 정규화 검토 (3NF 준수)
- **1NF**: 모든 컬럼이 원자값(Atomic Value)을 가지며 반복 그룹이 없습니다.
- **2NF**: 모든 테이블이 단일 기본키(`*_id`)를 사용하므로 부분 함수 종속성이 존재하지 않습니다.
- **3NF**: 이행적 함수 종속성을 제거했습니다.
  - `events` 테이블에 `category_name`이나 파생 통계 값(`applicant_count`)을 저장하지 않고 `category_id` 외래키 참조 및 `COUNT` 집계 쿼리로 계산합니다.
  - `applications` 테이블에 학생 이름·학과나 행사명·장소를 중복 저장하지 않고 `user_id`, `event_id` 외래키로 연결하여 `JOIN`으로 조회합니다.

---

## 3. 프로젝트 파일 구조

```text
campus-event-management/
├── app.py             # Streamlit 웹 UI 및 메뉴별 기능 구현
├── db.py              # TiDB Cloud 연결 관리, 트랜잭션, SQL CRUD 및 통계 계층
├── schema.sql         # 4개 테이블, PK/FK/UNIQUE/CHECK 제약조건 및 인덱스 정의
├── seed.sql           # 각 테이블 10건 이상의 샘플 데이터 (분류 10, 학생 12, 행사 12, 신청 24)
├── requirements.txt   # Python 패키지 의존성
├── .env.example       # 환경변수 템플릿 (실제 비밀번호 미포함)
├── .gitignore         # .env, secrets.toml 등 민감 정보 제외 설정
└── README.md          # 프로젝트 설명 및 실행·배포 가이드
```

---

## 4. 구현된 필수 기능

- **대시보드 (행사 현황)**: 전체 행사 수, 모집중 행사 수, 등록 학생 수, 누적 신청 완료 건수, 분류별 행사·신청 차트 및 주요 행사 현황 표시
- **행사 검색 및 조건별 조회**: 키워드(행사명/주관/장소/설명), 분류, 진행 상태, 행사 기간 필터링 및 상세 정보 조회
- **행사 신규 등록 / 수정 / 삭제**: 입력값 및 정원 하한 검증, 삭제 전 연결된 신청 인원 경고 및 확인 체크박스 필수 적용
- **학생 정보 등록 및 조회**: 학번/이메일 중복 검증, 학번·이름·학과·학년 조건 조회 및 학생별 신청 이력 확인
- **행사 신청 및 신청자 조회**: `SELECT ... FOR UPDATE` 트랜잭션 기반 정원 검증, `UNIQUE(user_id, event_id)` 중복 신청 차단, 신청 취소 및 정원 마감 자동 전환/복원
- **행사별 신청 인원 확인**: 정원 대비 신청 인원, 취소 인원, 잔여석, 충원율(%) 실시간 집계

---

## 5. 로컬 실행 및 TiDB Cloud 연동 방법

### 1) 가상환경 생성 및 패키지 설치
```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2) 환경변수 파일(`.env`) 작성
`.env.example`을 복사해 `.env` 파일을 만들고 TiDB Cloud에서 발급받은 접속 정보를 입력합니다.
```bash
cp .env.example .env
```

### 3) 데이터베이스 테이블 및 샘플 데이터 생성
앱 실행 후 좌측 메뉴의 **`⚙️ DB 연결 및 초기화`** 화면에서 **`schema.sql 실행`** → **`seed.sql 실행`** 버튼을 순서대로 누르거나, TiDB Cloud SQL Editor / MySQL 클라이언트에서 직접 `schema.sql`, `seed.sql`을 실행합니다.

### 4) Streamlit 앱 실행
```bash
streamlit run app.py
```

---

## 6. GitHub 및 Streamlit Community Cloud 배포 방법

1. `.env` 파일이 `.gitignore`에 의해 제외되어 있는지 확인한 후 GitHub 저장소에 Push 합니다.
2. [Streamlit Community Cloud](https://share.streamlit.io/)에서 해당 GitHub 저장소와 `app.py`를 선택하여 배포합니다.
3. 앱의 **Settings → Secrets**에 아래와 같이 TiDB Cloud 접속 정보를 입력합니다.
   ```toml
   DB_HOST = "your-tidb-host.tidbcloud.com"
   DB_PORT = 4000
   DB_USER = "your-username"
   DB_PASSWORD = "your-password"
   DB_NAME = "campus_event"
   DB_SSL_VERIFY = true
   ```
4. 배포 완료 후 **`⚙️ DB 연결 및 초기화`** 메뉴에서 연결 테스트를 수행합니다.
