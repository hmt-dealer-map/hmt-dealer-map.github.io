# 야마하 딜러·서비스점 지도

**주소: https://hmt-dealer-map.github.io**

야마하 공식 홈페이지의 [딜러/서비스점 찾기](https://www.ysk.co.kr/support/find_dealer.php) 목록을 지도에 표시하는 페이지입니다. 휴대폰·PC 어디서든 로그인 없이 열립니다. 휴대폰에서는 "홈 화면에 추가"를 하면 앱처럼 쓸 수 있습니다.

- 4S 딜러: 노랑 · 딜러점: 야마하 블루 · 서비스점: 연보라 마름모
- 점포를 누르면 주소·전화·대표자, 전화 걸기·카카오 길찾기·네이버지도 버튼이 나옵니다.

## 자동 업데이트

- 매일 아침 06:17(한국시간)에 GitHub 자동 작업(`.github/workflows/update.yml`)이 원본 사이트를 읽어 `data/dealers.json`을 갱신하고 지도를 다시 배포합니다.
- 신규·폐점·정보 변경은 페이지 아래 "변경 이력"에 자동으로 기록됩니다.
- **바로 갱신하고 싶을 때:** 저장소 → Actions → "딜러 목록 확인 및 지도 배포" → **Run workflow**
- **안전장치:** 점포를 하나도 못 읽거나 직전보다 30% 넘게 줄면 저장하지 않고 실패로 끝납니다(기존 지도 유지).
- 3일 넘게 확인이 멈추면 지도 상단에 경고 문구가 뜹니다. 그때 Actions 화면에서 실패 이유를 확인하세요. 원본 사이트 구조가 바뀐 경우 `scripts/update.py` 수정이 필요합니다.

## 파일 구성

| 파일 | 내용 |
|---|---|
| `index.html` | 지도 페이지 |
| `config.js` | 카카오맵 JavaScript 키 (비워 두면 OpenStreetMap으로 표시) |
| `data/dealers.json` | 점포 데이터·마지막 확인 시각·변경 이력 (자동 갱신) |
| `data/sgg.geojson` | 시군구 경계 (점포의 시군구 이름을 붙이는 데 사용, vuski/admdongkor 2026-10-01 기준) |
| `scripts/update.py` | 원본 사이트를 읽어 비교·갱신하는 스크립트 (Python 표준 라이브러리만 사용) |
| `lib/`, `fonts/` | Leaflet 지도 라이브러리, Pretendard 글꼴 |

## 인수인계 체크리스트

1. **GitHub 조직:** 후임 GitHub 계정을 `hmt-dealer-map` 조직에 **Owner**로 초대 (조직 → People → Invite member → Role: Owner). 후임이 수락한 뒤 기존 담당자는 조직에서 나가면 됩니다. 비밀번호 공유 불필요, 지도 주소는 그대로 유지됩니다.
2. **카카오맵 키:** 카카오 개발자 사이트(developers.kakao.com) → 해당 앱 → 멤버 메뉴에서 후임을 초대한 뒤 **앱 소유자를 후임으로 변경** (기존 소유자 계정으로 로그인해서 해야 하므로 퇴사 전에 진행). 또는 후임이 새 키를 발급받아 `config.js`의 `kakaoKey`만 교체하고, 카카오 앱의 사이트 도메인에 `https://hmt-dealer-map.github.io`를 등록.
3. **오류 알림 받기:** 자동 작업 실패 알림 메일은 예약 일정을 마지막으로 수정한 사람에게 갑니다. 후임이 `.github/workflows/update.yml`의 cron 줄을 한 번 수정·저장(예: 분 값 변경)하면 이후 알림이 후임에게 갑니다.
4. **확인:** Actions에서 Run workflow를 한 번 실행해 초록색(성공)인지, 지도 상단 "마지막 확인" 시각이 바뀌는지 확인.
