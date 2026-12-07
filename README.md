# 스웨덴 대도시권 아동보호 행정 연구

스웨덴 51개 대도시권 및 전국 290개 지방정부의 공식 자료를 확보·검증하고, 이주배경 인구구성과 아동복지 행정지표(조사기간 U33401·U33402, 교육보장 서면절차 VIND28)를 분석한 재현 패키지와 한국어 학술논문입니다.

## 최신 『유럽연구』 3차 개정판 (`ksces_revision_20261207_v3`) — 2026-12-07

- **[26쪽 본문 PDF](ksces_revision_20261207_v3/main.pdf)** · [편집용 `main.tex`](ksces_revision_20261207_v3/main.tex) · [학회 서식 `preamble.tex`](ksces_revision_20261207_v3/preamble.tex)
- **[11쪽 통합 보충자료 PDF](ksces_revision_20261207_v3/supplement.pdf)** · [`supplement.tex`](ksces_revision_20261207_v3/supplement.tex) (5대 방법론 보완 표 S1–S11·그림 S1 + 전국·말뫼 공간 아틀라스 그림 S2–S8 + 대도시권 51개 전수표 S12 통합)
- **[5대 심사 크리틱 대응 및 수치 검증 로그](ksces_revision_20261207_v3/CRITIQUE_AND_REVISION_LOG_20261207.md)** · [v3 재현·컴파일 안내](ksces_revision_20261207_v3/README.md) · [연구 요약 노트](RESEARCH_NOTE_KO.md)

기존 `ksces_revision_20261128_v2`를 토대로 5대 핵심 크리틱을 공식 원자료(Kolada API v3, SCB TAB4824 2015·2021–2024년, Socialstyrelsen 2026-6-10349) 재추출 및 신규 계량 진단으로 전면 보완했습니다: (1) 사례 1 대도시권 미보고 7곳 MNAR 선택 경계·120일 지연 스트레스 검정 및 사례 2 스톡홀름·예테보리 포함 Papke–Wooldridge 포괄 분수로짓(`N=276`), (2) 대도시권 중앙값(U33402) Pop20 WLS(`+6.56`일, `p=.0046`, LOO 43/43 유의)와 평균(U33401) 괴리의 스톡홀름 우측꼬리 왜도(`-2.94`일, `p=.048`) 해명, (3) 2015년 사전공변량·2024년 동시대 로짓 분리, 2021–2023년 말 전년도 시차(`t-1`) 완전 3개년 패널 정합, VIND28 24개월 주기상 만료 불가 1년 이탈률(`0→1→0`, **44.83%**) 측정 잡음 검정, (4) SoL 법정 4개월(120일) 상한 검정 및 사례 2 아동 이주배경 비중(`F, Q`) 정합, (5) 스웨덴 재정형평화 조건을 명시한 한국 정책 시사점 정비 및 191 대 190 표본 차이(`Söderköping`, 0582) 특정. 이전 판본(`ksces_revision_20261128_v2/`, `ksces_submission_20261128/`, `integrated_latex_20261118/`, `paper/`)과 원자료는 모두 그대로 보존합니다.

## 이전 『유럽연구』 2차 개정판 및 1차 투고판 — 2026-11-28

- **[2차 개정판 (`ksces_revision_20261128_v2/main.pdf`)](ksces_revision_20261128_v2/main.pdf)** · [수정 대응표](ksces_revision_20261128_v2/Sweden_Paper_Revision_Report.md) · [안내](ksces_revision_20261128_v2/README.md)
- **[19쪽 1차 투고본 PDF](ksces_submission_20261128/main.pdf)**: 핵심 표 14개·그림 2개, 학회 각주 인용. 국·영문 요약과 참고문헌 포함.
- [편집용 main.tex](ksces_submission_20261128/main.tex) · [Overleaf용 전체 소스 ZIP](ksces_submission_20261128/source_bundle.zip)
- [10쪽 보충자료](ksces_submission_20261128/supplement.pdf) · [수치 재검증·편집 보고서](ksces_submission_20261128/verification_report.pdf)
- [계산 결과와 재현 범위](ksces_submission_20261128/README.md) · [해시·실행 명령·버전 기록](ksces_submission_20261128/audit/runs/recheck-001/manifest.json)

공개 DML 재구현을 재실행한 검증 가능 수치로 원고를 갱신했습니다. 균형 TWFE/within-between 신뢰구간 차이는 CR1의 모수 수 보정 차이로 확인했습니다. 원래 DML 실행 코드의 정확 복원이나 2024년 개혁의 인과적 식별을 뜻하지 않으며, 후속 재정 통합분석의 공개 재현 범위도 구별했습니다. 이전 원고·원자료는 그대로 보존합니다.

- [한국어 정책논문 PDF](paper/output/Sweden_ChildProtection_Policy_Draft_KO.pdf)
- [편집 가능한 Word 원고](paper/output/Sweden_ChildProtection_Policy_Draft_KO.docx)
- [완전한 Markdown 원고](paper/output/Sweden_ChildProtection_Policy_Draft_KO.md)
- [자료와 분석 실행 안내](ANALYSIS_README.md)
- [영향력과 일차차분 진단](results/two_parent_influence_report.md)
- [2024년 51개 지방정부 데이터](data/metro_51_2024.csv)
- [2022–2025년 패널](data/metro_51_panel.csv)
- [도구변수 가능성 검토](results/iv_audit.md)
- [전체 공개 패키지 ZIP](sweden_child_protection_public_bundle.zip)

## 전문가 관점 검토와 별도 데이터 해설

- [개정 논문의 주장과 세 관점 검토](EXPERT_REVIEW_KO.md)
- [SUPPLEMENTARY 데이터 해설 PDF](paper/output/SUPPLEMENTARY_Data_Guide_KO.pdf)
- [SUPPLEMENTARY 편집용 Word](paper/output/SUPPLEMENTARY_Data_Guide_KO.docx)
- [GitHub에서 읽는 데이터 해설](SUPPLEMENTARY.md)
- [실제 Nynäshamn 계산 예제 CSV](results/supplementary_worked_example.csv)
- [핵심 변수의 단위와 분모 사전](results/supplementary_data_dictionary.csv)
- [문체 규칙 적용과 남은 경고](tools/README.md)

개정 제목은 **이주배경 인구가 많은 지역의 조사는 더 오래 걸리는가**다. 검토는 정책학·계량경제학·학술 편집의 세 AI 보조 역할로 수행했으며 외부 전문가 심사를 뜻하지 않는다. 기존 자료와 회귀 추정치는 유지했다.

## VIND28에서 출발한 서술 개정

교육보장 절차에 관한 VIND28의 질문에서 시작해, 지역의 조사기간 자료로 무엇을 확인할 수 있는지 살펴보도록 원고를 고쳤습니다. [개정 설명과 공식 출처 확인](NARRATIVE_REVISION_KO.md)에서 연결 논리와 해석 범위를 확인할 수 있습니다.

## 2026년 11월 개정

[개정 내용과 추가 분석 재현 안내](UPGRADE_NOTES_KO.md)에서 군집 부트스트랩, 전년도 인구비중 비교, 비율 변화 분해와 시범사업 평가 설계를 확인할 수 있습니다. 원자료와 기존 분석용 CSV는 유지했습니다.

## 핵심 결과

2024년 평균 조사기간은 44개 지방정부에서 관측되며 평균 100.70일입니다. 지역 간 단면 관계는 작고 정밀하지 않습니다. 일부 지역 내 변화의 계수는 양수이나 영향력이 큰 지방정부와 기간에 민감합니다. 양부모 해외 출생 비중의 기본 패널 계수는 1%포인트당 6.70일이며, 가장 영향력이 큰 세 지방정부를 함께 제외하면 3.21일로 낮아집니다. 인접 연도 차분은 정밀하지 않지만 2022–2024년 양 끝 시점 차분은 더 강한 양의 관계를 보입니다.

이 결과는 지방정부 수준의 사회복지 조사기간에 관한 연관성입니다. 이주배경 아동 개인의 보호 지연, 가정폭력 사건의 대기기간이나 시설 입소 지연을 측정하거나 인과효과를 식별한 결과가 아닙니다. 검증된 도구변수가 없어 2SLS는 수행하지 않았습니다.

## 재현

```bash
python -m pip install -r requirements.txt
python analysis.py
python panel_followup.py
python panel_influence.py
python verify.py
```

공식 원자료가 포함되어 있어 분석부터는 오프라인 실행이 가능합니다. 자료를 새로 취득하려면 `retrieve.py`, `fetch_scb.py`를 먼저 실행합니다. Word 원고의 생성·출력은 [paper 안내](paper/README.md)를 참고하세요.

## 공개본 처리

공식 응답의 관측값과 파일 본문은 그대로 보존했습니다. 공개가 불필요한 HTTP 쿠키 헤더와 개인 컴퓨터 경로는 로그에서 제거했으며, 변경 내역은 `PUBLICATION_NOTES.json`에 있습니다. 임시 렌더링 이미지와 참고문서 추출 텍스트는 배포 대상이 아닙니다. 원자료와 제3자 문헌의 이용 조건은 각 원출처를 따릅니다.
