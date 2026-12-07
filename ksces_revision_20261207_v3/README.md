# 한국유럽학회 『유럽연구』 3차 개정본 (`ksces_revision_20261207_v3`, 2026-12-07)

이 디렉터리는 기존 투고·개정판(`ksces_submission_20261128/`, `ksces_revision_20261128_v2/`)을 바탕으로 **5대 핵심 심사 크리틱**을 공식 원자료(Kolada API v3, SCB TAB4824 API v2, Socialstyrelsen 2026-6-10349) 재추출 및 신규 계량 분석으로 전면 해결한 3차 개정 패키지입니다.

## 주요 파일

- **[본문 PDF (26쪽, 『유럽연구』 서식)](main.pdf)** · [편집용 `main.tex`](main.tex) · [`preamble.tex`](preamble.tex)
- **[통합 보충자료 PDF (11쪽, 표 S1–S12 · 그림 S1–S8)](supplement.pdf)** · [편집용 `supplement.tex`](supplement.tex)
  - 5대 방법론 보완 진단(표 S1–S11, 그림 S1)과 기존 공간 주제도·확률 대비 아틀라스(그림 S2–S8), 대도시권 51개 전수 관측표(표 S12)를 하나로 통합했습니다.
- **[5대 심사 크리틱 대응 및 수치 검증 로그](CRITIQUE_AND_REVISION_LOG_20261207.md)**
- **동봉 정적 글꼴 (`fonts/`)**: `LiberationSerif`, `NanumMyeongjo`, `NanumGothic` 정적 TTF 동봉(추가 폰트 설치 없이 `xelatex main.tex` 및 `xelatex supplement.tex` 즉시 컴파일 가능).
- **재현 스크립트 (`scripts/`) 및 공식 원자료 (`data/raw/`)**:
  - `scripts/01_download_official_data.py` & `scripts/01b_download_kolada_clean.py`: Kolada API v3(13개 KPI, 연도별 290개 전수), SCB TAB4824(2015, 2021–2024년 0–17·0–20세), SCB 대도시권 분류, Socialstyrelsen 2026 원자료 다운로드.
  - `scripts/02_run_enhanced_analysis.py`: 기존 수치 100% 재현 + MNAR 경계, 24개월 주기 응답변동성, 시차($t-1$) 패널, 법정 120일 초과 검정, 아동비중 정합 모형 계산 (`results/enhanced_audit_results.json`).
  - `scripts/02b_finalize_audit_and_figures.py`: singleton 정합 TWFE, 21개 주 해석적 CR1 군집 샌드위치 분수로짓($N=276$), 본문·보충자료 벡터 그림 3종 생성 (`results/final_exact_results.json`, `figures/fig1_*.pdf`, `fig2_*.pdf`, `figS1_*.pdf`).

## 오프라인 재현 및 컴파일

공식 원자료(`data/raw/`)와 정적 글꼴(`fonts/`)이 포함되어 있어 바로 재현 및 PDF 조판이 가능합니다.

```bash
# 1. 실증 분석 및 그림 재생성
python scripts/02_run_enhanced_analysis.py
python scripts/02b_finalize_audit_and_figures.py

# 2. 『유럽연구』 양식 PDF 컴파일 (XeLaTeX 2패스)
xelatex main.tex && xelatex main.tex
xelatex supplement.tex && xelatex supplement.tex
```

## 핵심 개정 요약 (`v2` → `v3`)

1. **비관측 선택(MNAR) 경계 및 제1·2도시 포괄 분수로짓**: 사례 1 대도시권 미보고 7곳(Botkyrka, Upplands Väsby, Göteborg, Huddinge 등) 전원 법정 120일 지연 가정 스트레스 검정(Pop20 WLS $+0.153$일, $p=.672$) 및 Manski 경계 추가; 사례 2 스톡홀름·예테보리 연속 비율($[0,1]$) 포함 Papke–Wooldridge 분수로짓($N=276$) 전면 병행.
2. **중앙값(U33402) 대 평균(U33401) 괴리 전면 해명**: 대도시권 중앙값 Pop20 WLS($+6.56$일, $p=.0046$, LOO 43/43 유의)가 평균($+3.62$일, $p=.159$)과 갈리는 이유가 스톡홀름의 우측꼬리 확대(평균$-$중앙값 기울기 $-2.94$일, $p=.048$)임을 규명하고 초록·결론의 서술 균형을 조정.
3. **사후 통제 편향 제거, 완전 3개년 시차($t-1$) 정합 및 24개월 주기 응답 잡음 검정**: 2015년 사전공변량(`L_Base15`)·2024년 동시대(`L_Contemp24`) 로짓을 기준 모형으로 격상; 2021–2023년 말 SCB TAB4824를 추가 확보해 2022–2024년 상반기 조사기간과 시점 정합(평균 WLS $+2.44$일, $p=.415$; 중앙값 WLS $+5.18$일, $p=.054$); VIND28 24개월 주기상 만료 불가한 2025년 신규 충족 기관의 1년 반전율($0\to 1\to 0$)이 **44.83%(26/58)**(고비중 45.00% 대 비교 44.74%)임을 입증.
4. **법정 4개월(120일) 상한 및 아동 이주배경 비중 정합**: SoL 법정 120일 초과 확률·일수 전 사양 영(null, $p>.33$) 확인; 사례 2 로짓에 사례 1과 동일한 아동 이주배경 비중($F_{0\text{--}17}, Q_{0\text{--}17}$) 투입 시 이진·포괄·아동인구가중 전 사양 영(null, $Q_{0\text{--}17}$ OR $0.846\text{--}0.960$, $p\ge .170$).
5. **제도적 조건부 시사점 및 세부 감사 완결**: 스웨덴 재정형평화(*kommunala utjämningssystemet*) 조건을 명시한 한국 정책 시사점 정비, 2015·2024년 8개 횡단면 BH 보정 검산표(표 S5), 191 대 190 표본 차이 1곳(**Söderköping, 0582**) 특정.
