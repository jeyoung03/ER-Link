# ER-LINK: 응급환자 골든타임 사수를 위한 지역 병원 병상 & 이동 동선 통합 제어

## 팀원 역할 분담

| 역할 | 담당 분야 | 주요 업무 |
| :--- | :--- | :--- |
| **jeyoung03** | **웹 백엔드 API 서버 개발 및 프론트앤드** | • FastAPI 기반 REST API 설계 및 구현 (Auth, Hospital, Amb, Admin)<br>• JWT(HS256) 인증·인가 및 Argon2id 비밀번호 암호화<br>• SSE(Server-Sent Events) 기반 실시간 이송 요청/수락 알림 구축<br>• MongoDB Atlas 연동 및 Cloudflare R2 이미지 저장 처리<br>• 외부 API(교통·병원 정보) 수집 스케줄러 및 CloudType 배포 |
| **팀원 A** | **AI 개발 (중증도 예측)** | • 환자 상처 사진 기반 중증도 예측 AI 모델 개발 및 학습<br>• 예측 모델 추론 로직 구현 및 백엔드 연동 지원 |
| **팀원 B** | **웹 프론트엔드 (React)** | • 병원용·관리자용 웹 대시보드 UI/UX 개발 (React, Tailwind CSS)<br>• 실시간 수용 관제, 병상 현황, 계정 승인 및 지도 시각화 구현 |
| **팀원 C** | **모바일 앱 (Flutter)** | • 구급대원용 모바일 애플리케이션 개발 (Flutter/Dart)<br>• 환자 등록, 이송 요청, 실시간 길찾기 및 위치 전송 기능 구현 |

**개발 기간:** 2026.09.01 ~ 2026.12.21

## 설치 및 실행 방법

### 1. 백엔드 패키지 설치

`backend` 폴더에서 CMD를 실행한 후 다음 명령어를 입력합니다.

```bash
pip install -r requirements.txt
```
또는 `installpackage.bat` 파일을 실행하면 필요한 Python 패키지가 설치됩니다.

### 2. 프론트엔드 패키지 설치

`frontend` 폴더에서 다음 명령어를 실행합니다.

```bash
npm install
```

### 3. 서버 실행

#### 백엔드 서버

`backend` 폴더에서 다음 명령어를 실행합니다.

```bash
python -m uvicorn main:app --reload
```

#### 프론트엔드 서버

`frontend` 폴더에서 다음 명령어를 실행합니다.

```bash
npm run dev
```

또는 `run.bat` 파일을 실행하여 프론트엔드 개발 서버를 실행할 수 있습니다.

---

## 4. 프로젝트 개요
* **배경 및 목적**: 응급환자 이송 시 병상 및 수술실 가용 여부를 일일이 전화로 확인해야 하는 비효율과 '응급실 뺑뺑이' 문제를 해결하기 위해, 실시간 응급의료 자원 정보 공유 및 최적 경로 기반 병원 추천 플랫폼을 구축했습니다.
* **핵심 가치**: 구급대원(모바일) - 병원(웹) - 관리자(웹) 간의 **실시간 양방향 정보 연계**를 통해 응급환자의 골든타임 확보에 기여합니다.

---

## 5. 기술 스택 (Backend & Infra)

| 구분 | 기술 스택 | 선정 이유 및 활용 |
| :--- | :--- | :--- |
| **Framework** | FastAPI (Python) | 비동기 처리 지원으로 높은 성능 확보 및 Swagger 자동 문서화 |
| **Database** | MongoDB (Atlas) | JSON 기반 유연한 문서 구조로 병원/환자/교통 데이터 관리 |
| **Storage** | Cloudflare R2 | 환자 상처 사진 등 오브젝트 스토리지 저장 및 연동 |
| **Real-time** | SSE (Server-Sent Events) | 서버→클라이언트 단방향 실시간 알림에 최적화된 경량 구조 |
| **Auth / Security** | JWT (HS256), Argon2id | 무상태(Stateless) 인증/권한 제어 및 최신 비밀번호 해싱 적용 |
| **Map / Routing** | OpenStreetMap (OSM) | Haversine 직선거리 및 다익스트라(Dijkstra) 최단 시간 경로 탐색 |
| **Deployment** | CloudType, GitHub | 백엔드 서버 배포 및 버전 관리 |

---

## 6. 시스템 아키텍처 & 실시간 통신 구조

<img width="567" height="618" alt="image01" src="https://github.com/user-attachments/assets/9a179473-b9a9-4ce7-935b-1084171ace9e" />


* **실시간 통신 흐름**: 구급대원 이송 요청(API) → 서버 → 병원 화면 알림(SSE) → 병원 수락/거절(API) → 서버 → 구급대원 화면 알림(SSE)

### 병원 추천 흐름도
![병원 흐름도](https://github.com/user-attachments/assets/083857bb-e385-4e35-a96e-a028e7b8ca94)
---

## 7. 담당 역할 및 구현한 API 명세

### 7.1. Auth API (인증 및 권한 관리)
* `POST /auth/register` : 회원가입 (Argon2id 비밀번호 해싱)
* `POST /auth/login` : 로그인 및 JWT(HS256) 토큰 발급
* `POST /auth/link/requests` : 병원/구급대원 계정 발급 요청
* `GET /auth/me` : 현재 사용자 역할 및 아이디 반환
* `GET /auth/link/hospitals` : 해당 병원 `hpid` 반환

### 7.2. Hospital API (병원 관제 및 수용)
* `GET /hospital/sse` : 병원 실시간 알림용 SSE 접속
* `GET /hospital/info` / `er` / `equipment` / `stats` : 병원 기본, 응급실·수술실, 장비 현황 및 통계 조회
* `PATCH /hospital/status` : 병원 응급실, 수술실 가용 정보 변경
* `GET /hospital/requests/list` : 요청 환자 리스트 조회
* `PATCH /hospital/requests/{patientid}/decision` : 요청 환자 수용·거절 처리
* `GET /hospital/accepted` : 병원별 수락된 환자 리스트 조회
* `GET /hospital/map` / `ambs` : 병원 위치 및 담당 구급대원 위치 조회

### 7.3. Amb API (구급대원 이송 지원)
* `GET /amb/sse` : 구급대원 실시간 알림용 SSE 접속
* `POST /amb/emergency/call` : 응급구조(이송) 요청
* `GET /amb/patient/list` : 구급대원별 수행한 환자 리스트 조회
* `POST /amb/location` : 서버에 구급차 현재 위치 전송
* `GET /amb/incidents/nearby` : 구급차 기준 직선거리 10km 이내 교통 돌발 정보 조회
* `POST /amb/arrived` : 환자 이송 종료 처리

### 7.4. Admin API (관리자 통합 관제)
* `GET /admin/account/requests` : 계정 발급 요청 목록 조회
* `PATCH /admin/account/requests/{request_id}/decision` : 계정 발급 승인·거절 처리
* `GET /admin/user/list` : 전체 유저 목록 조회
* `GET /admin/hospital/map` : 응급실 보유 병원 위치 조회
* `GET /admin/ambs` : 모든 구급차(amb) 위치 조회
* `POST /admin/hospital/all/first` / `traffic/info/first` : 병원 정보 및 교통 소통·돌발 정보 수동 초기화/작성

---

## 8. 핵심 백엔드 로직 (트러블슈팅 및 알고리즘)
1. **최적 경로 기반 병원 추천 & 길찾기**
   * 출발·도착 좌표와 가까운 도로를 OSM 노드와 매칭
   * `Haversine` 공식으로 1차 직선거리 계산 후, 실시간 교통 소통 정보로 비용 산출 (API 오류 시 기본 속도 Fallback 처리)
   * 돌발 구간 시간 패널티를 적용하고 **다익스트라(Dijkstra)** 알고리즘으로 최단 시간 경로 및 ETA 산출
2. **백그라운드 데이터 수집 스케줄러**
   * 5~10분 주기로 외부 API(교통 소통, 돌발, 병원 정보)를 비동기 호출하여 MongoDB에 가공·저장
   * 외부 API 응답 실패 시 기존(과거) 데이터를 유지하여 서비스 연속성 보장
3. **SSE 기반 저지연 알림**
   * 단방향 알림이 필요한 환경에 맞춰 WebSocket 대신 경량화된 SSE를 채택하여 이송 요청 및 수락·거절 결과 즉시 전송

---

## 9. 프로젝트 한계점 및 향후 개선 방향
* 실제 119 구급 시스템 및 병원 전산망 미연동으로 인한 실시간 병상·장비 데이터의 신뢰성 한계 → **실제 의료기관 API 연동 필요**
* 외부 교통 데이터 의존도 존재 → **데이터 정합성 검증 및 AI 기반 병원 매칭 알고리즘 고도화**

## 10. 실행화면
### 병원 메인 페이지
![병원 메인](https://github.com/user-attachments/assets/2b5c656c-4762-4e0b-ad2b-3566faf9af44)

### 관리자 계정 허용 페이지
![관리자 계정](https://github.com/user-attachments/assets/8d662cc8-572a-46c6-960b-1f925cc56022)

### 관리자 관제 페이지
![관리자 계정](https://github.com/user-attachments/assets/a7ff4fb3-a1c5-458a-b696-b92cfe8eb03f)


https://er-capstone-g.onrender.com
