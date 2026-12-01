# 1단계: 온통대전 주유소 수집 앱 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 폰에서 온통대전 '가맹점 찾기 → 주유소' 목록을 끝까지 읽어 GitHub에 올리고, 그 원본에서 캐시백 제공 주유소 목록(`data/partners.json`)을 만든다.

**Architecture:** 앱은 "스크롤 + 화면 트리 덤프 + 업로드"만 한다(파싱 없음). 파싱은 GitHub Actions의 Python이 한다. 온통대전 화면이 바뀌어도 APK를 다시 설치하지 않고 파서만 고치면 되게 하려는 분리다. APK는 Actions에서 빌드해 Release `latest`로 배포한다.

**Tech Stack:** Kotlin, Android AccessibilityService (minSdk 26, compile/targetSdk 35), AGP 8.7.3, Kotlin 2.0.21, Gradle wrapper 8.14.3, JDK 17 (CI) · Python 3.11 + pytest · GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-01-ontong-fuel-map-design.md` (5.1, 5.2, 7단계 1)

## Global Constraints
- 패키지명 `kr.talkaboutme.ontongscan`, 앱 이름 "온통 주유소 수집".
- 앱은 온통대전의 가맹점 목록 화면만 읽는다. 다른 화면·다른 앱에서는 수집 버튼을 띄우지 않는다(반목표).
- 토큰·오피넷 키는 저장소에 넣지 않는다. 토큰은 앱 내부 저장소에만.
- 업로드 경로: `data/raw/scan-YYYYMMDD-HHMMSS.json` (KST). 대상 저장소 기본값 `talkaboutme/ontong_oil_list`, 브랜치 `main`.
- 확실하지 않은 캐시백 여부는 `null`(확인 필요). `false`로 추측하지 않는다.
- 로컬에서는 안드로이드 빌드 불가 → Kotlin은 CI에서만 컴파일·테스트된다. CI 실패 시 Gradle 출력 끝 60줄을 `::error` 주석으로 남겨 공개 API로 읽을 수 있게 한다.

## Raw scan 계약 (앱 → 파서)
```json
{ "schema": 1, "app_version": "0.1.0", "source_package": "<온통대전 패키지>",
  "started_at": "2026-12-01T16:30:00+09:00", "finished_at": "...",
  "end_reason": "no_change|scroll_failed|max_pages|cancelled|left_app",
  "screen": {"w": 1080, "h": 2400},
  "pages": [ {"index": 0, "nodes": [
     {"i": 0, "p": -1, "d": 0, "cls": "android.widget.FrameLayout", "text": null,
      "desc": null, "vid": null, "b": [0,0,1080,2400], "clk": false, "scr": false} ]} ] }
```
`i` 노드 번호(페이지 내), `p` 부모 번호, `d` 깊이, `b` 화면 좌표 [l,t,r,b], `clk` 클릭 가능, `scr` 스크롤 가능.

## partners.json 계약 (파서 → 2단계)
```json
{ "schema": 1, "scanned_at": "...", "source": "data/raw/scan-....json", "count": 2,
  "stations": [ {"name": "(자)유한가스", "phone": "042-222-2700",
                 "address": "대전 중구 중촌동198-1번지 198-2", "cashback": true} ] }
```

## Review Focus
1. 한 주유소가 페이지 경계에서 잘림(상호는 n쪽, 주소·표시는 n+1쪽) → 반쪽 레코드가 남지 않고, 겹쳐 스크롤된 다음 쪽의 완전한 항목으로 합쳐진다.
2. 캐시백 표시가 그림이라 글자가 없음 → `cashback: null`. `false`가 아니다.
3. 항목 아래 태그 칩 "캐시백"(단독) → 제공 표시로 읽지 않는다. "캐시백 제공"/"캐시백 미제공"(줄바꿈 포함)만 인정.
4. 자리표시 전화 `042-0000-0000` → `phone: null`.
5. 수집 중 사용자가 온통대전을 벗어나거나 팝업이 뜸 → `end_reason: left_app`으로 멈추고, 주유소 항목이 없는 쪽은 파서가 무시한다.
6. 목록 추가분이 늦게 로딩됨(네트워크 느림) → 화면이 잠깐 안 바뀌어도 끝으로 판단하지 않는다. 대기를 늘려 세 번 연속 같을 때만 종료.

---

### Task 1: 파서 + 파싱 워크플로

**Files:**
- Create: `scripts/parse_scan.py`, `tests/test_parse_scan.py`, `tests/fixtures/scan_sample.json`, `.github/workflows/parse-scan.yml`, `.gitignore`, `requirements-dev.txt` (`pytest`)

**Interfaces:**
- Produces: `extract_items(page: dict) -> list[dict]` (각 항목 `name, phone, address, cashback, top`), `parse_scan(scan: dict) -> list[dict]` (중복 제거된 `name, phone, address, cashback`), `build_partners(scan: dict, source: str) -> dict` (partners.json 계약), CLI `python scripts/parse_scan.py [SCAN_PATH] -o data/partners.json` (SCAN_PATH 생략 시 `data/raw/`의 가장 최근 파일).

- [ ] **Step 1: fixture 작성** — 사용자 스크린샷의 목록을 본뜬 2쪽짜리 scan. 1쪽: 신대전셀프(미제공, 042-0000-0000), 유한가스(제공), 뉴월드에너지(미제공), 대성바이오 상호만(주소·표시는 화면 밖). 2쪽: 대성바이오 전체(제공), 차세대주유소(표시 노드 없음), 가수원주유소(제공, 표시가 "캐시백\n제공"). 각 항목 아래 태그 텍스트 "일반 충전금", "캐시백", "정책수당" 포함. 표시는 상호보다 위·왼쪽 좌표에 둔다.
- [ ] **Step 2: 실패하는 테스트 작성**
```python
def test_badge_and_fields():           # 유한가스: cashback True, phone "042-222-2700", address "대전 중구 중촌동198-1번지 198-2", name "(자)유한가스"
def test_placeholder_phone_is_none():   # 신대전셀프: phone None, cashback False
def test_tag_chip_not_badge():          # 차세대주유소: cashback None (태그 "캐시백"만 있음)
def test_split_across_pages_merged():   # parse_scan 결과에 대성바이오 1건, address "대전 대덕구 한밭대로1180", cashback True
def test_multiline_badge():             # 가수원주유소 cashback True
def test_dedupe_keeps_order():          # 이름 순서 [신대전셀프…, 유한가스, 뉴월드, 대성바이오, 차세대, 가수원], 6건
def test_page_without_stations_ignored(): # 주유소 항목 없는 쪽 추가해도 결과 동일
def test_build_partners_schema():       # schema 1, count 6, source 문자열 그대로
```
- [ ] **Step 3: 실패 확인** — `python -m pytest tests -q` → 모듈 없음으로 FAIL.
- [ ] **Step 4: 구현** — 항목 기준점은 `text`가 `[주유소]`로 시작하는 노드. 항목 영역 = (기준점 top − 기준점 높이) ~ 다음 기준점의 같은 값. 영역 안 노드의 text/desc를 모아: 전화 `\d{2,3}-\d{3,4}-\d{4}`, 주소 `^대전\s`, 표시 `캐시백\s*미제공` → False, `캐시백\s*제공` → True, 그 외 None. 영역이 화면 아래로 잘렸으면(다음 기준점 없음 + 주소 없음) 불완전 표시. 중복 키 (name, address 또는 None); 불완전 항목은 같은 name의 완전 항목으로 대체; True/False 충돌 시 None.
- [ ] **Step 5: 통과 확인** — `python -m pytest tests -q` → 8 passed.
- [ ] **Step 6: 워크플로** — `parse-scan.yml`: `push` (paths `data/raw/**`) + `workflow_dispatch`, `permissions: contents: write`, Python 3.11, `python scripts/parse_scan.py -o data/partners.json`, 변경 있으면 `github-actions[bot]`로 커밋·푸시.
- [ ] **Step 7: Commit** — `feat: 수집 원본 파서와 파싱 워크플로`

### Task 2: 안드로이드 프로젝트 + 순수 Kotlin 단위 + 빌드 워크플로

**Files:**
- Create: `settings.gradle.kts`, `build.gradle.kts`, `gradle.properties`, `gradlew`, `gradlew.bat`, `gradle/wrapper/*` (로컬 `gradle wrapper --gradle-version 8.14.3 --offline`), `app/build.gradle.kts`, `app/keystore/release.jks` (keytool, 별칭 `ontong`, 비밀번호는 build.gradle.kts에 평문 — 설계 5.2), `app/src/main/AndroidManifest.xml`(최소), `app/src/main/java/kr/talkaboutme/ontongscan/ScanModel.kt`, `ScanJson.kt`, `ScanEndDetector.kt`, `GitHubUploader.kt`, `app/src/test/java/kr/talkaboutme/ontongscan/*Test.kt`, `.github/workflows/build-apk.yml`

**Interfaces:**
- Produces:
  - `data class SnapNode(i: Int, p: Int, d: Int, cls: String?, text: String?, desc: String?, vid: String?, b: IntArray, clk: Boolean, scr: Boolean)`
  - `data class ScanPage(index: Int, nodes: List<SnapNode>)`
  - `data class Scan(appVersion: String, sourcePackage: String, startedAt: String, finishedAt: String, endReason: String, screenW: Int, screenH: Int, pages: List<ScanPage>)`
  - `object ScanJson { fun encode(scan: Scan): String }` — 손으로 쓴 JSON(따옴표·역슬래시·줄바꿈·제어문자 이스케이프, null 그대로), 계약의 키 이름 그대로.
  - `class ScanEndDetector(repeatLimit: Int = 3) { fun fingerprint(page: ScanPage): String; fun isEnd(page: ScanPage): Boolean; fun sameAsLast(page: ScanPage): Boolean }` — 텍스트·desc 목록의 결합 문자열을 지문으로, 같은 지문이 연속 `repeatLimit`번이면 `isEnd` true. `sameAsLast`는 대기 시간을 늘릴지 판단용.
  - `object GitHubUploader { fun buildRequest(repo: String, path: String, token: String, body: ByteArray, message: String): UploadRequest; fun send(req: UploadRequest): UploadResult }` — `UploadRequest(url, method="PUT", headers, json)`; url `https://api.github.com/repos/{repo}/contents/{path}`, 헤더 `Authorization: Bearer {token}`, `Accept: application/vnd.github+json`, `X-GitHub-Api-Version: 2022-11-28`; json `{"message":…,"content":<base64 NO_WRAP>,"branch":"main"}`. `UploadResult(ok: Boolean, code: Int, error: String?)`.

- [ ] **Step 1: 실패하는 테스트 작성**
```kotlin
// ScanJsonTest: encode 결과에 "\"schema\":1", "\"end_reason\":\"no_change\"", "\"text\":null", "\"b\":[0,0,1080,2400]" 포함; text "가\"나\\다\n" → "가\\\"나\\\\다\\n"
// ScanEndDetectorTest: 같은 페이지 3번 → 2번째 isEnd false·sameAsLast true, 3번째 isEnd true; 다른 페이지가 끼면 카운트 리셋
// GitHubUploaderTest: url ".../repos/talkaboutme/ontong_oil_list/contents/data/raw/scan-20261201-163000.json", method "PUT", Authorization "Bearer t", json의 content == Base64("abc") == "YWJj", branch "main"
```
- [ ] **Step 2: 빌드 워크플로 작성** — `build-apk.yml`: push(paths `app/**`, `*.gradle.kts`, `gradle/**`, 이 파일) + `workflow_dispatch`; `permissions: contents: write`; temurin 17; `gradle/actions/setup-gradle@v4`; `./gradlew --console=plain testDebugUnitTest assembleRelease 2>&1 | tee build.log`; 실패 시 `tail -n 60 build.log`를 `%0A`로 이어 `::error title=gradle::…` 출력 후 exit 1; 성공 시 APK를 `ontong-scan.apk`로 복사, `gh release delete latest -y --cleanup-tag || true`, `gh release create latest ontong-scan.apk --title "수집 앱 (최신)" --notes "<커밋 SHA>"` (`GH_TOKEN: ${{ github.token }}`).
- [ ] **Step 3: 실패 확인** — 구현 없이 푸시 → CI의 `testDebugUnitTest`가 컴파일 오류로 FAIL(주석 확인: `curl -s https://api.github.com/repos/talkaboutme/ontong_oil_list/check-runs/<id>/annotations`).
- [ ] **Step 4: 구현** — 위 Interfaces 그대로.
- [ ] **Step 5: 통과 확인** — CI 성공, `https://github.com/talkaboutme/ontong_oil_list/releases/latest/download/ontong-scan.apk` 200.
- [ ] **Step 6: Commit** — `feat: 안드로이드 프로젝트, 스캔 JSON·종료 감지·업로드 요청 단위, APK 빌드 워크플로`

### Task 3: 접근성 서비스 + 설정 화면 (기기 검증)

**Files:**
- Create: `app/src/main/java/kr/talkaboutme/ontongscan/NodeSnapshot.kt`, `ScannerService.kt`, `ScanStore.kt`, `MainActivity.kt`, `app/src/main/res/xml/scanner_service.xml`, `app/src/main/res/values/strings.xml`
- Modify: `app/src/main/AndroidManifest.xml` (서비스·액티비티·`INTERNET`·`<queries>` MAIN/LAUNCHER)

**Interfaces:**
- Consumes: Task 2의 `Scan`, `ScanPage`, `SnapNode`, `ScanJson.encode`, `ScanEndDetector`, `GitHubUploader`.
- Produces: `NodeSnapshot.capture(root: AccessibilityNodeInfo): List<SnapNode>` (깊이 우선, 모든 노드), `ScanStore` (prefs 키 `token`, `repo`, `target_package`, `last_scan_file`, `last_result`; `saveScan(json): File`, `pendingUpload(): File?`), `TargetApp.find(pm: PackageManager): String?` (런처 앱 중 라벨에 "온통대전" 또는 "대전사랑" 포함).

- [ ] **Step 1: 서비스 설정** — `scanner_service.xml`: 이벤트 `typeWindowStateChanged|typeWindowContentChanged`, `canRetrieveWindowContent=true`, `canPerformGestures=true`, 설명 문자열 "온통대전 가맹점 목록 화면에서만 주유소 목록을 읽습니다."
- [ ] **Step 2: 수집 버튼** — `TYPE_ACCESSIBILITY_OVERLAY` 둥근 버튼(오른쪽 가장자리 세로 중앙), 전경 패키지가 `target_package`일 때만 표시. 누르면 수집 시작, 수집 중에는 "중지 n쪽" 표시·누르면 `cancelled`.
- [ ] **Step 3: 수집 루프** — 반복: `capture(rootInActiveWindow)` → 페이지 추가 → `isEnd`면 `no_change` 종료 → 스크롤 → 대기. 스크롤은 **천천히 끄는 제스처**가 기본: 가장 큰 `isScrollable` 노드 영역(없으면 화면)의 가로 중앙에서, 영역 높이의 55%만큼 아래→위로 900ms 동안 드래그(`dispatchGesture`, 관성 튕김 없이). 한 번에 화면보다 적게 움직여 앞뒤 쪽이 겹치게 하려는 것(경계에서 잘린 항목이 다음 쪽에서 온전히 보임). 제스처가 거부되면 `ACTION_SCROLL_FORWARD`로 대체, 둘 다 실패하면 `scroll_failed`. 대기: 기본 1000ms; 지문이 직전과 같으면 로딩 중일 수 있으므로 2000ms, 4000ms로 늘려 다시 확인한 뒤에야 `no_change`(= `ScanEndDetector(repeatLimit = 3)`). 전경 패키지가 바뀌면 `left_app`, 300쪽이면 `max_pages`. 종료 시 `ScanJson.encode` → `saveScan` → 백그라운드 스레드에서 업로드, 결과를 토스트와 `last_result`에 기록.
- [ ] **Step 4: 설정 화면** — 코드로 만든 단순 화면: 토큰 입력(가림), 저장소 입력(기본값), 감지된 온통대전 패키지 표시, "접근성 설정 열기", "업로드 다시 시도"(pendingUpload), 마지막 결과 표시.
- [ ] **Step 5: CI 확인** — 푸시 → 빌드 성공, 새 APK Release.
- [ ] **Step 6: 기기 검증 (사용자)** — APK 설치 → 접근성 켜기 → 토큰 입력 → 온통대전 주유소 목록에서 수집 → `data/raw/`에 파일 생성, 파싱 워크플로가 `data/partners.json` 생성. Claude가 원본을 보고 파서를 실제 구조에 맞게 보정(Task 1 fixture를 실제 데이터 일부로 교체해 테스트 유지).
- [ ] **Step 7: Commit** — `feat: 접근성 수집 서비스와 설정 화면`
