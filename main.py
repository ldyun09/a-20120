import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
)

# 음수 부호 깨짐 방지
plt.rcParams["axes.unicode_minus"] = False

st.set_page_config(
    page_title="수질 측정망 데이터를 활용한 조류 발생 여부 예측",
    layout="wide",
)

# 상단 제목
st.title("수질 측정망 데이터를 활용한 조류(녹조) 발생 여부 예측 보고서")
st.caption("학번: 20120 | 데이터 출처: 환경 빅데이터 플랫폼 (물환경수질측정망운영결과DB)")

# 사이드바 설정
st.sidebar.header("분석 설정")
uploaded_file = st.sidebar.file_uploader(
    "물환경수질측정망운영결과DB CSV 파일 업로드", type=["csv"]
)

cpa_threshold = st.sidebar.number_input(
    "조류 발생 판단 기준치 (클로로필-a, mg/m³)",
    min_value=1.0,
    max_value=100.0,
    value=15.0,
    step=1.0,
    help="기준치 이상이면 1(조류 발생), 미만이면 0(미발생)으로 분류합니다.",
)

# 핵심 수질 변수
FEATURE_COLS = [
    "temp",
    "ph_val",
    "do_val",
    "bod_val",
    "cod_val",
    "ss_val",
    "tn_val",
    "tp_val",
    "ec_value",
    "toc_val",
]
TARGET_COL = "cpa_val"
KEY_COLS = FEATURE_COLS + [TARGET_COL]

COL_NAMES_KR = {
    "temp": "수온(temp)",
    "ph_val": "pH(ph_val)",
    "do_val": "용존산소(do_val)",
    "bod_val": "BOD(bod_val)",
    "cod_val": "COD(cod_val)",
    "ss_val": "부유물질(ss_val)",
    "tn_val": "총질소(tn_val)",
    "tp_val": "총인(tp_val)",
    "ec_value": "전기전도도(ec_value)",
    "toc_val": "총유기탄소(toc_val)",
    "cpa_val": "클로로필-a(cpa_val)",
}

# 탭 구성 (보고서 목차 순)
tab1, tab2, tab3, tab4 = st.tabs(
    ["1~3. 개요 및 문제 정의", "4. 데이터 전처리", "5~7. 분할 및 로지스틱 회귀 학습", "8~9. 평가 및 결론"]
)

with tab1:
    st.subheader("1. 데이터 찾기")
    st.write(
        "환경 빅데이터 플랫폼(envbigdata)에서 물환경수질측정망운영결과DB 데이터를 CSV 파일로 다운로드하여 사용하였다."
    )

    st.subheader("2. 데이터 살펴보기")
    st.write(
        "수질측정지점, 조사기관명, 조사기관 위치, 수위, 유량, 수온, 수소이온농도(pH), 용존산소(DO), "
        "부유물질(SS), 총질소(TN), 총인(TP), 클로로필-a 등의 항목으로 구성되어 있으며 일부 결측치가 존재한다."
    )

    st.subheader("3. 문제 정의")
    st.write(
        "하천 및 호소에서 발생하는 조류(녹조)는 수질 오염과 생태계 교란을 유발한다. "
        "본 프로젝트에서는 물환경수질측정망의 수온, pH, 용존산소, BOD, COD, 부유물질, 총질소, 총인, "
        "전기전도도, 총유기탄소 데이터를 독립변수로 설정하고, 클로로필-a(cpa_val) 농도가 기준치 이상인지 여부를 "
        "조류 발생(1)과 미발생(0)으로 정의한 종속변수로 설정하여 조류 발생 여부를 예측하고자 한다."
    )

if uploaded_file is None:
    st.info(
        "왼쪽 사이드바에서 `물환경수질측정망운영결과DB_2021년_01월.csv` 파일을 업로드하면 "
        "전처리, 8:2 층화 분할, 로지스틱 회귀 모델 학습 및 평가 결과가 자동으로 실행됩니다."
    )
    st.stop()


# CSV 읽기 (인코딩 자동 대응)
@st.cache_data
def load_csv(file):
    for enc in ["utf-8", "cp949", "euc-kr", "utf-8-sig"]:
        try:
            file.seek(0)
            return pd.read_csv(file, encoding=enc)
        except Exception:
            continue
    raise ValueError("CSV 인코딩을 읽을 수 없습니다.")


df = load_csv(uploaded_file)

# 4. 결측치 전처리 3단계
raw_rows = len(df)
df_step1 = df.dropna(subset=KEY_COLS, how="all")
df_step2 = df_step1.dropna(subset=[TARGET_COL])
df_clean = df_step2.dropna(subset=KEY_COLS).copy()

# 종속변수 생성 (기준치 이상: 1, 미만: 0)
df_clean["target"] = (df_clean[TARGET_COL] >= cpa_threshold).astype(int)

with tab2:
    st.subheader("4. 데이터 전처리 (결측치 처리)")
    st.write(
        "수온, pH, DO, TN, TP 등 핵심 수질 지표가 전부 비어 있는 행은 아무런 정보가 없으므로 삭제하였다. "
        "종속변수(cpa_val)가 비어 있는 행은 임의 대체 시 모델이 왜곡된 정답을 학습할 수 있으므로 삭제하였다. "
        "나머지 일부 독립변수만 비어 있는 소수의 행 역시 데이터 손실 영향이 적고 충분한 표본이 확보되어 삭제하였다."
    )

    col_a, col_b, col_c, col_d = st.columns(4)
    col_a.metric("원본 전체 행 수", f"{raw_rows:,}행")
    col_b.metric("1단계(전부 결측 삭제) 후", f"{len(df_step1):,}행")
    col_c.metric("2단계(cpa_val 결측 삭제) 후", f"{len(df_step2):,}행")
    col_d.metric("최종(독립변수 결측 삭제) 후", f"{len(df_clean):,}행")

    st.markdown("#### 조류 발생(1) / 미발생(0) 클래스 분포")
    class_counts = df_clean["target"].value_counts().sort_index()
    n_zero = int(class_counts.get(0, 0))
    n_one = int(class_counts.get(1, 0))
    c1, c2 = st.columns(2)
    c1.metric("미발생 (0)", f"{n_zero:,}행 ({n_zero / len(df_clean) * 100:.1f}%)")
    c2.metric("조류 발생 (1)", f"{n_one:,}행 ({n_one / len(df_clean) * 100:.1f}%)")

    st.markdown("#### 전처리 후 핵심 수질 변수 기초통계량")
    desc_df = df_clean[KEY_COLS].describe().T[["count", "mean", "std", "min", "50%", "max"]]
    desc_df.index = [COL_NAMES_KR[c] for c in desc_df.index]
    desc_df.columns = ["개수", "평균", "표준편차", "최솟값", "중앙값", "최댓값"]
    st.dataframe(desc_df.round(3), use_container_width=True)

# 5. 데이터 분할 (8:2, 층화 추출)
X = df_clean[FEATURE_COLS]
y = df_clean["target"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

# 7. 훈련 데이터 표준화 및 로지스틱 회귀 모델 학습
scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)

model = LogisticRegression(max_iter=1000, random_state=42)
model.fit(X_train_scaled, y_train)
y_pred = model.predict(X_test_scaled)

# 8. 모델 평가 지표
acc = accuracy_score(y_test, y_pred)
prec = precision_score(y_test, y_pred, zero_division=0)
rec = recall_score(y_test, y_pred, zero_division=0)
f1 = f1_score(y_test, y_pred, zero_division=0)

with tab3:
    st.subheader("5. 데이터 분할")
    st.write(
        f"모델의 학습과 공정한 성능 평가를 위해 전처리를 마친 총 {len(df_clean):,}행의 데이터를 "
        f"훈련 데이터(Train)와 테스트 데이터(Test)로 8:2 비율로 분할하였다 "
        f"(훈련 데이터 {len(X_train):,}행, 테스트 데이터 {len(X_test):,}행). "
        "8:2 비율은 모델이 수질 지표의 패턴을 충분히 학습할 수 있는 데이터(80%)를 확보하면서도, "
        "과적합 여부를 검증하고 객관적인 일반화 성능을 평가하기에 충분한 테스트 데이터(20%)를 남기는 "
        "표준적인 분할 방식이기 때문에 선정하였다. 이때 조류 발생 여부(종속변수)의 비율이 한쪽으로 치우쳐 "
        "모델이 편향되는 것을 방지하기 위해 층화 추출(stratify=y) 방식을 적용하였다."
    )

    st.subheader("6. 알고리즘 선정")
    st.write(
        "본 프로젝트의 목표는 수질 지표를 바탕으로 조류 발생 여부(1)와 미발생(0)이라는 두 가지 범주를 분류하는 "
        "이진 분류 문제이므로 로지스틱 회귀(Logistic Regression) 알고리즘을 선정하였다. "
        "로지스틱 회귀는 시그모이드 함수를 통해 특정 사건이 발생할 확률을 0과 1 사이의 값으로 계산할 수 있다."
    )

    st.subheader("7. 훈련 데이터 로지스틱 회귀 학습 결과")
    coefs = model.coef_[0]
    coef_df = pd.DataFrame(
        {
            "변수": [COL_NAMES_KR[c] for c in FEATURE_COLS],
            "표준화 회귀계수": coefs,
            "오즈비(Odds Ratio)": np.exp(coefs),
        }
    ).sort_values("표준화 회귀계수", key=abs, ascending=False)

    st.dataframe(coef_df.round(4), use_container_width=True, hide_index=True)

with tab4:
    st.subheader("8. 테스트 데이터 모델 평가")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Accuracy (정확도)", f"{acc:.3f}")
    m2.metric("Precision (정밀도)", f"{prec:.3f}")
    m3.metric("Recall (재현율)", f"{rec:.3f}")
    m4.metric("F1-Score", f"{f1:.3f}")

    cm = confusion_matrix(y_test, y_pred)
    cm_df = pd.DataFrame(
        cm,
        index=["실제 미발생(0)", "실제 발생(1)"],
        columns=["예측 미발생(0)", "예측 발생(1)"],
    )
    st.markdown("#### 혼동 행렬 (Confusion Matrix)")
    st.table(cm_df)

    st.subheader("9. 결론")
    st.write(
        f"클로로필-a 기준치 {cpa_threshold:.1f} mg/m³를 적용해 훈련 데이터로 학습한 로지스틱 회귀 모델의 "
        f"테스트 정확도는 {acc:.3f}, 정밀도는 {prec:.3f}, 재현율은 {rec:.3f}, F1-Score는 {f1:.3f}으로 평가되었다. "
        "향후 여름철(수온 상승기) 데이터를 추가해 학습하면 조류 발생 예측 성능을 더 높일 수 있다."
    )
