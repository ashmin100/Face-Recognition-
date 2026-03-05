# DeepFace API Service

FastAPI와 DeepFace를 활용한 얼굴 인식 및 근태 관리용 API 서비스입니다.  
**ArcFace** 모델과 **RetinaFace** 디텍터를 사용하여 높은 정확도의 얼굴 분석, 등록, 인증 기능을 제공합니다.

## 🛠 기술 스택

- **Language**: Python 3.10+
- **Framework**: FastAPI, Uvicorn
- **AI/ML**: DeepFace, TensorFlow (tf-keras), OpenCV, Pillow
- **Database**: MariaDB (SQLAlchemy ORM)
- **Etc**: NumPy (Vector handling)

---

## 📂 디렉토리 구조

```
.
├── app/
│   ├── core/           # 설정 (DB URL 등)
│   ├── db/             # DB 세션 및 엔진
│   ├── models/         # SQLAlchemy 모델 (User 등)
│   ├── routers/        # API 엔드포인트 (Face, Health)
│   ├── services/       # 비즈니스 로직 (DeepFace 분석, 매칭)
│   ├── utils/          # 유틸리티 (파일 처리, 이미지 그리기, 타입 변환)
│   └── main.py         # 앱 진입점
├── data/
│   ├── encodings/      # 등록된 얼굴 임베딩 파일 (.npy)
│   └── images/         # (테스트용) 임시 이미지 저장소
├── results/            # (테스트용) 분석 결과 저장소
├── .gitignore
├── requirements.txt
└── test_*.py           # 테스트 스크립트
```

---

## 🚀 설치 및 실행 가이드 (Windows)

### 1. 환경 설정
Python 3.10 이상이 필요합니다.

```powershell
# 가상환경 생성
python -m venv .venv

# 가상환경 활성화
.venv\Scripts\activate

# 필수 패키지 설치
pip install -r requirements.txt
# (tf-keras 등 의존성 포함)
```

### 2. 데이터베이스 설정 (MariaDB)
MariaDB에 `attendance_db` 데이터베이스를 생성하고, `users` 테이블을 준비합니다.
(프로젝트 실행 시 SQLAlchemy가 자동으로 생성하지 않는 경우 아래 쿼리 참고)

```sql
CREATE DATABASE attendance_db;

USE attendance_db;

CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    profile_image VARCHAR(255), -- .npy 파일 경로 저장
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE attendance_log (
    id BIGINT(20) NOT NULL AUTO_INCREMENT,
    employee_id VARCHAR(50) NOT NULL,
    employee_name VARCHAR(100) NOT NULL,
    action_type ENUM('IN','OUT') NOT NULL,
    action_at DATETIME NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX idx_employee_id (employee_id),
    INDEX idx_action_at (action_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
```

`app/core/config.py` 파일에서 DB 접속 정보를 확인/수정하세요.

### 3. 서버 실행

```powershell
uvicorn app.main:app --reload
```
- 서버 주소: `http://localhost:8000`
- API 문서 (Swagger): `http://localhost:8000/docs`

---

## 📡 주요 API 기능

### 얼굴 인식 API

#### 1. 얼굴 등록 (Register)
- **URL**: `POST /api/v1/face/register`
- **설명**: 사용자 이름, 사번과 함께 얼굴 이미지를 업로드합니다.
- **동작**:
    1. 이미지에서 얼굴을 감지하고 임베딩 벡터(512차원, ArcFace)를 추출합니다.
    2. 벡터를 `.npy` 파일로 `data/encodings/`에 저장합니다.
    3. DB에 사용자 정보와 `.npy` 파일 경로를 저장합니다.

#### 2. 1:1 얼굴 검증 (Verify)
- **URL**: `POST /api/v1/face/verify`
- **설명**: 두 장의 이미지가 동일인인지 확인합니다.
- **용도**: 특정 인물 여부 확인 (예: 신분증 대조).

#### 3. 1:N 얼굴 식별 (Identify)
- **URL**: `POST /api/v1/face/identify`
- **설명**: 업로드된 사진의 인물이 DB에 등록된 사용자 중 누구인지 찾습니다.
- **동작**:
    1. 입력 이미지의 얼굴 벡터 추출.
    2. DB에 등록된 모든 사용자의 `.npy` 파일을 로드.
    3. 코사인 유사도(Cosine Distance)를 계산하여 가장 가까운 사용자를 반환합니다.

#### 4. 시각화 디버깅 (Visualize)
- **URL**: `POST /api/v1/face/identify/visualize`
- **설명**: 이미지를 업로드하면, 식별된 사용자 이름과 바운딩 박스를 그려진 이미지로 반환합니다.
- **특징**: 한글 이름 표시 지원 (OpenCV + Pillow).

### 출퇴근 관리 API

#### 5. 자동 출퇴근 체크 (Check In/Out)
- **URL**: `POST /api/v1/attendance/check-in-out`
- **설명**: 얼굴 인식으로 사용자를 식별하고 자동으로 출퇴근을 기록합니다.
- **특징**:
    - 마지막 기록이 IN이면 OUT을, OUT이면 IN을 자동으로 기록
    - 여러번 출입 가능 (출근 → 외출 → 복귀 → 퇴근)

#### 6. 출퇴근 이력 조회
- **URL**: `GET /api/v1/attendance/history/{employee_id}`
- **설명**: 특정 직원의 출퇴근 기록을 조회합니다.

#### 7. 직원 상태 조회
- **URL**: `GET /api/v1/attendance/status/{employee_id}`
- **설명**: 직원의 현재 상태(근무중/퇴근/미출근)를 확인합니다.

📄 **자세한 내용은 [출퇴근 API 가이드](ATTENDANCE_API_GUIDE.md)를 참고하세요.**

---

## 📝 참고 사항

- **임베딩 파일**: 얼굴 특징 벡터는 `.npy` (NumPy binary) 포맷으로 저장되어 빠르고 효율적입니다.
- **모델**: 기본적으로 `ArcFace` 모델을 사용하여 인식률이 높습니다.
- **디텍터**: `RetinaFace`를 사용하여 얼굴 검출 성능을 강화했습니다 (`enforce_detection=True`).
