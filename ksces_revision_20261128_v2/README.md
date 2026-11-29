# 스웨덴 아동복지 행정 논문 개정 패키지 (2026-11-28 / 4차 아카이브 검증 완료)

「스웨덴 지방정부의 이주배경 인구구성과 아동복지 행정의 지역적 이질성: 조사기간과 교육보장 서면절차의 비교」 최종 개정 원고, 심사 대응표(F02), 공식 원자료·아카이브 보강분 및 재현 스크립트 패키지입니다.

## 구성 파일
- `main.tex`, `preamble.tex`, `figures/`: 한국유럽학회(KSECS) XeLaTeX 최종 개정 원고(표 30개·그림 10개, 참고문헌 31편) 및 그림 10종
- `Sweden_Paper_Revision_Checklist.md`: 수정 작업명세서 원문
- `Sweden_Paper_Revision_Report.md`: 항목별 최종 수정 대응표(F02) 및 검산 보고서(F01)
- `official_data/`:
  - `national_child_background_panel.csv` — SCB TAB4824 공식 API 전국 290개 지방정부(2015·2022–2024년, 0–17세 & 0–20세)
  - `kolada_u33402_median.csv`, `kolada_N30223.csv`, `kolada_U33816.csv` — Kolada API v3 중앙값 조사일수 및 사회복지사 인력·경력 지표
  - `soc_2026_vind.xlsx` (`2026-6-10349.xlsx`), `soc_2026_method.pdf` (`2026-6-10331.pdf`) — Socialstyrelsen 2026 공식 Excel 및 방법서
  - `socialstyrelsen_archive/` — Socialstyrelsen 2018–2022년 연도별 공식 원자료(`2018-6-8-resultat.xls`, `2019-6-8-resultat.xlsx`, `2020-6-6790-resultat.xlsx`, `2021-6-7403-resultat.xlsx`, `2022-6-7933-resultat.xlsx`) 및 **2024년 공식 방법서(`2024-6-9148.pdf`)**
  - `vind28_measurement_audit.csv` — 2018–2026년 VIND28 문항·점검주기·288개 모집단 원자료 코드 전수 대조표(체크리스트 A01 산출물)
  - `scb_boundaries.zip` (`Kommun_Sweref99TM.shp`) — SCB 공식 290개 지방정부 행정경계
- `scripts/`: 보강 실증 분석 및 검증 스크립트 5종 (`run_supplemental_analyses.py`, `fetch_scb_and_kolada.py`, `analyze_national_fpq.py`, `run_b06_and_scb_contiguity.py`, `audit_vind28_archive_2018_2026.py`)
