# 유럽연구 투고 원고 — 2026-11-28 재구성본

- **본문 `main.pdf`: 19쪽**. 핵심 표 14개, 요약 그림 2개, 각주 인용 20개, 참고문헌·자료 28개. 국·영문 요약과 참고문헌 포함.
- `supplement.pdf`: 별도 보충자료 10쪽. 표 11개와 그림 8개.
- `verification_report.pdf`: 수치 교정, 검증 범위, 인용·구성 변경 기록.
- 원고는 기존 31쪽 편집본을 보존한 채 재구성했다. 이전 수치가 검증된 것처럼 보존하지 않고 아래 범위로 구분했다.

## 컴파일
Overleaf에 source_bundle.zip을 새 프로젝트로 업로드하고 Main document `main.tex`, Compiler **XeLaTeX**를 선택한다. `fonts/`와 `figures/`를 유지한다. 보충자료는 main document를 `supplement.tex`로 바꾸어 컴파일한다.

로컬: `xelatex main.tex` 2회, `xelatex supplement.tex` 2회. XeTeX 기반 Tectonic 0.17.0에서도 검증했다. A4·학회 여백·본문 10.5bp/18.3bp·각주 8.5bp/12bp를 유지했다. HWP 출력과의 완전한 조판 일치는 보장하지 않는다.

## 수치 처리
1. 균형표본 N=120, G=40에서 TWFE K=43과 within-between K=7의 CR1 보정 차이가 두 신뢰구간 차이를 정확히 설명한다. 두 계수는 6.554615로 일치한다. 구간을 임의로 같게 바꾸지 않았다.
2. 공개 DML 재구현을 재실행했다. 변화 대비는 +9.243960 / -11.207644 / -18.432645%p로 공개 저장값과 일치한다. 원래 보고치의 실행 코드를 복원한 정확 재현은 아니다.
3. 2023년 대비 2025·2026년의 동일 가중 평균은 -0.981842%p, 95% 구간 [-23.869207, 21.905523]. 평균 영향함수에서 구간을 계산했다. 이전 4.70/4.87을 혼용하지 않는다.
4. 10개 공개 주 분할 진단의 저장된 영향함수에서 군집 SE를 재계산했다. 이 10개 사양을 이번에 모두 새로 학습한 것은 아니다.
5. 2026-11-26 전국 재정 로짓의 데이터·실행 코드는 확인한 공개 트리에 없다. 해당 분석은 기존 통합분석 보존 결과로 구별했다.

## 공개 계산의 재실행
입력은 `audit/public_repo/`에 고정 버전으로 동봉했다. 기준: https://github.com/duomo77/2ndbrainforsocialscience/tree/68b90a341d4ec91bdf26cd0ed9759bfc45170573/sweden-child-protection

Python 3.12 이상에서 `pip install -r requirements-audit.txt` 후 `python audit/rerun_public_audit.py`를 실행한다. 새 `audit/reruns/` 하위 폴더에 재실행하며 기존 배포 증거를 유지한다.

입력·출력 해시, 명령, 시드와 라이브러리 버전: `audit/runs/recheck-001/manifest.json`.
계산 결과: `audit/runs/recheck-001/results.json`.
웹 주소 점검: `audit/web_sources_checked_20261128.json`.
조판 검증: `audit/document_validation.json`, `audit/table_widths.json`.

## 인용·제출 정보
첫 각주는 완전한 서지정보, 재인용은 약식 정보로 구성했다. 인터넷 자료 검색일은 2026-11-28이다. 학회 규정: https://ksces.or.kr/homepage/custom/rules4
저자명·소속·직위·지원정보·실제 투고일은 제공되지 않아 입력하지 않았다.
