# 스웨덴 아동복지 행정 논문 개정 패키지 (2026-11-28)

「스웨덴 지방정부의 이주배경 인구구성과 아동복지 행정의 지역적 이질성: 조사기간과 교육보장 서면절차의 비교」 개정 원고, 심사 대응표(F02), 공식 원자료 보강분 및 재현 스크립트 패키지입니다.

## 구성 파일
- `main.tex`, `preamble.tex`, `figures/`: 한국유럽학회(KSECS) XeLaTeX 개정 원고 및 그림 10종
- `Sweden_Paper_Revision_Checklist.md`: 수정 작업명세서 원문
- `Sweden_Paper_Revision_Report.md`: 항목별 수정 대응표(F02) 및 검산 보고서(F01)
- `official_data/`:
  - `national_child_background_panel.csv` — SCB TAB4824 공식 API 전국 290개 지방정부(2015·2022–2024년, 0–17세 & 0–20세)
  - `kolada_u33402_median.csv`, `kolada_N30223.csv`, `kolada_U33816.csv` — Kolada API v3 중앙값 조사일수 및 사회복지사 인력·경력 지표
  - `soc_2026_vind.xlsx` (`2026-6-10349.xlsx`), `soc_2026_method.pdf` (`2026-6-10331.pdf`) — Socialstyrelsen 2026 공식 Excel 및 방법서
  - `scb_boundaries.zip` (`Kommun_Sweref99TM.shp`) — SCB 공식 290개 지방정부 행정경계
- `scripts/`: 보강 실증 분석 및 검증 스크립트 4종 (`run_supplemental_analyses.py`, `fetch_scb_and_kolada.py`, `analyze_national_fpq.py`, `run_b06_and_scb_contiguity.py`)
