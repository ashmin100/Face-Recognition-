# 출퇴근 관리 API 가이드

## 📋 개요

얼굴 인식 기반 자동 출퇴근 체크 시스템입니다.
- **자동 IN/OUT 토글**: 마지막 기록을 확인하여 자동으로 출근(IN)/퇴근(OUT)을 결정합니다
- **여러번 출입 가능**: 출근 → 외출 → 복귀 → 퇴근 등 여러번 IN/OUT 기록이 가능합니다
- **얼굴 인식 기반**: 등록된 사용자의 얼굴을 인식하여 자동으로 신원을 확인합니다

---

## 🎯 동작 원리

### IN/OUT 자동 판단 로직

```
1. 사용자가 얼굴 이미지 업로드
2. 시스템이 얼굴 인식으로 사용자 식별
3. DB에서 해당 직원의 마지막 출퇴근 기록 조회
4. 다음 액션 결정:
   - 마지막 기록이 없음 → IN (첫 출근)
   - 마지막 기록이 IN → OUT (외출/퇴근)
   - 마지막 기록이 OUT → IN (복귀/출근)
5. 새로운 기록 저장
```

### 사용 시나리오 예시

```
[아침] 첫 출근          → IN
[점심] 외출            → OUT
[점심] 복귀            → IN
[오후] 회의실 이동      → (기록 안 함)
[저녁] 퇴근            → OUT

다음날:
[아침] 출근            → IN
[저녁] 퇴근            → OUT
```

---

## 📡 API 엔드포인트

### 1. 출퇴근 체크 (자동 IN/OUT)

**`POST /api/v1/attendance/check-in-out`**

얼굴 인식으로 사용자를 식별하고 자동으로 출퇴근을 기록합니다.

#### 요청 (Request)

```http
POST /api/v1/attendance/check-in-out
Content-Type: multipart/form-data

file: (이미지 파일)
```

#### 응답 (Response)

**성공 시 (200)**
```json
{
  "success": true,
  "message": "출근 처리되었습니다",
  "action_type": "IN",
  "employee_id": "E001",
  "employee_name": "홍길동",
  "action_at": "2025-12-21T09:00:00"
}
```

**실패 시**
- `400`: 얼굴을 찾을 수 없음
- `404`: 등록된 사용자가 없거나 일치하는 사용자를 찾을 수 없음
- `500`: 서버 오류

---

### 2. 특정 직원 출퇴근 이력 조회

**`GET /api/v1/attendance/history/{employee_id}`**

특정 직원의 최근 출퇴근 기록을 조회합니다.

#### 요청 (Request)

```http
GET /api/v1/attendance/history/E001?limit=10
```

**쿼리 파라미터**
- `limit` (선택): 조회할 최대 개수 (기본 10, 최대 100)

#### 응답 (Response)

```json
[
  {
    "id": 15,
    "employee_id": "E001",
    "employee_name": "홍길동",
    "action_type": "OUT",
    "action_at": "2025-12-21T18:00:00",
    "created_at": "2025-12-21T18:00:00"
  },
  {
    "id": 14,
    "employee_id": "E001",
    "employee_name": "홍길동",
    "action_type": "IN",
    "action_at": "2025-12-21T13:00:00",
    "created_at": "2025-12-21T13:00:00"
  },
  {
    "id": 13,
    "employee_id": "E001",
    "employee_name": "홍길동",
    "action_type": "OUT",
    "action_at": "2025-12-21T12:00:00",
    "created_at": "2025-12-21T12:00:00"
  },
  {
    "id": 12,
    "employee_id": "E001",
    "employee_name": "홍길동",
    "action_type": "IN",
    "action_at": "2025-12-21T09:00:00",
    "created_at": "2025-12-21T09:00:00"
  }
]
```

---

### 3. 전체 직원 출퇴근 이력 조회

**`GET /api/v1/attendance/history`**

모든 직원의 최근 출퇴근 기록을 조회합니다.

#### 요청 (Request)

```http
GET /api/v1/attendance/history?limit=50
```

**쿼리 파라미터**
- `limit` (선택): 조회할 최대 개수 (기본 50, 최대 200)

#### 응답 (Response)

```json
[
  {
    "id": 15,
    "employee_id": "E001",
    "employee_name": "홍길동",
    "action_type": "OUT",
    "action_at": "2025-12-21T18:00:00",
    "created_at": "2025-12-21T18:00:00"
  },
  {
    "id": 14,
    "employee_id": "E002",
    "employee_name": "김철수",
    "action_type": "IN",
    "action_at": "2025-12-21T17:30:00",
    "created_at": "2025-12-21T17:30:00"
  }
]
```

---

### 4. 특정 직원 현재 상태 조회

**`GET /api/v1/attendance/status/{employee_id}`**

직원의 현재 출퇴근 상태를 확인합니다.

#### 요청 (Request)

```http
GET /api/v1/attendance/status/E001
```

#### 응답 (Response)

**근무중인 경우**
```json
{
  "success": true,
  "employee_id": "E001",
  "employee_name": "홍길동",
  "status": "근무중",
  "last_action": "IN",
  "last_action_at": "2025-12-21T09:00:00"
}
```

**퇴근한 경우**
```json
{
  "success": true,
  "employee_id": "E001",
  "employee_name": "홍길동",
  "status": "퇴근",
  "last_action": "OUT",
  "last_action_at": "2025-12-21T18:00:00"
}
```

**기록이 없는 경우**
```json
{
  "success": true,
  "employee_id": "E001",
  "employee_name": "홍길동",
  "status": "미출근",
  "last_action": null,
  "last_action_at": null
}
```

---

## 🧪 테스트 방법

### 1. 서버 실행

```powershell
# 가상환경 활성화
.venv\Scripts\activate

# 서버 시작
uvicorn app.main:app --reload
```

### 2. Swagger UI 접속

브라우저에서 `http://localhost:8000/docs` 접속

### 3. 테스트 시나리오

#### Step 1: 사용자 등록 (먼저 수행 필요)

```http
POST /api/v1/face/register
- file: 사용자 얼굴 사진
- employee_id: E001
- name: 홍길동
```

#### Step 2: 첫 출근 체크

```http
POST /api/v1/attendance/check-in-out
- file: 같은 사용자 얼굴 사진

→ 결과: "출근 처리되었습니다" (action_type: IN)
```

#### Step 3: 외출 체크

```http
POST /api/v1/attendance/check-in-out
- file: 같은 사용자 얼굴 사진

→ 결과: "퇴근 처리되었습니다" (action_type: OUT)
```

#### Step 4: 복귀 체크

```http
POST /api/v1/attendance/check-in-out
- file: 같은 사용자 얼굴 사진

→ 결과: "출근 처리되었습니다" (action_type: IN)
```

#### Step 5: 이력 확인

```http
GET /api/v1/attendance/history/E001

→ 결과: IN → OUT → IN 순서로 3개의 기록 확인
```

---

## 💾 데이터베이스 스키마

```sql
CREATE TABLE `attendance_log` (
    `id` BIGINT(20) NOT NULL AUTO_INCREMENT,
    `employee_id` VARCHAR(50) NOT NULL COLLATE 'utf8mb4_general_ci',
    `employee_name` VARCHAR(100) NOT NULL COLLATE 'utf8mb4_general_ci',
    `action_type` ENUM('IN','OUT') NOT NULL COLLATE 'utf8mb4_general_ci',
    `action_at` DATETIME NOT NULL,
    `created_at` DATETIME NULL DEFAULT current_timestamp(),
    PRIMARY KEY (`id`) USING BTREE,
    INDEX `idx_employee_id` (`employee_id`) USING BTREE,
    INDEX `idx_action_at` (`action_at`) USING BTREE
)
COLLATE='utf8mb4_general_ci'
ENGINE=InnoDB;
```

---

## 🔍 주요 기능 설명

### ✅ 여러번 출입이 가능한가?

**네, 가능합니다!**

시스템은 마지막 기록만 확인하여 다음 액션을 결정하므로, 하루에 여러번 출입이 가능합니다.

**예시:**
```
09:00 - 출근 (IN)
12:00 - 점심 외출 (OUT)
13:00 - 복귀 (IN)
15:00 - 회의실 이동 (기록 안 함)
18:00 - 퇴근 (OUT)
```

### ✅ 실수로 잘못 찍으면?

DB에서 직접 삭제하거나, 관리자 API를 추가로 만들어서 특정 기록을 삭제/수정할 수 있습니다.

### ✅ 얼굴 인식 정확도는?

- **모델**: ArcFace (고정밀 얼굴 인식 모델)
- **디텍터**: RetinaFace
- **임계값**: 0.68 (코사인 거리)

마스크나 안경을 착용하면 인식률이 떨어질 수 있습니다.

---

## 📌 참고 사항

1. **사용자 등록 필수**: 출퇴근 체크 전에 `/api/v1/face/register`로 사용자를 먼저 등록해야 합니다.

2. **타임존**: 서버의 현재 시간(`datetime.now()`)을 사용합니다. 필요시 `pytz`를 사용하여 한국 시간대로 설정할 수 있습니다.

3. **성능**: 
   - 얼굴 인식은 약 1-2초 소요
   - 등록된 사용자 수가 많을수록 식별 시간 증가

4. **보안**: 
   - 프로덕션 환경에서는 CORS 설정 제한 필요
   - API 인증/인가 추가 권장

---

## 🎉 완성된 API 목록

| 메소드 | 엔드포인트 | 설명 |
|--------|-----------|------|
| POST | `/api/v1/attendance/check-in-out` | 얼굴 인식 자동 출퇴근 체크 |
| GET | `/api/v1/attendance/history/{employee_id}` | 특정 직원 이력 조회 |
| GET | `/api/v1/attendance/history` | 전체 직원 이력 조회 |
| GET | `/api/v1/attendance/status/{employee_id}` | 특정 직원 현재 상태 조회 |

---

## 🚀 다음 단계 제안

1. **삭제/수정 API 추가**
   - 잘못된 기록을 삭제하거나 수정하는 관리자 API

2. **통계 API 추가**
   - 일별/월별 출근 통계
   - 근무 시간 계산
   - 지각/조퇴 체크

3. **실시간 알림**
   - WebSocket으로 실시간 출퇴근 알림
   - Slack/Discord 연동

4. **UI 개발**
   - React/Vue.js로 웹 대시보드 개발
   - 모바일 앱 개발

---

**문의사항이 있으시면 언제든지 알려주세요!** 🎯

