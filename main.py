import streamlit as st
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score

st.set_page_config(page_title="조류 발생 여부 예측 모델", layout="centered")

st.title("수질 데이터를 활용한 조류(녹조) 발생 여부 예측")
st.write("분류된 학습 데이터(80%)로 학습시킨 로지스틱 회귀 모델입니다.")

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


@st.cache_resource
def train_model(csv_path="물환경수질측정망운영결과DB_2021년_01월.csv", threshold=15.0):
    df = pd.read_csv(csv_path, encoding="utf-8")

    # 결측치 삭제 (1,231행 확보)
    df_clean = df.dropna(subset=KEY_COLS).copy()
    df_clean["target"] = (df_clean[TARGET_COL] >= threshold).astype(int)

    X = df_clean[FEATURE_COLS]
    y = df_clean["target"]

    # 8:2 층화 분할
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    # 표준화 및 로지스틱 회귀 모델 학습
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    model = LogisticRegression(max_iter=1000, random_state=42)
    model.fit(X_train_scaled, y_train)

    y_pred = model.predict(X_test_scaled)
    metrics = {
        "train_len": len(X_train),
        "test_len": len(X_test),
        "acc": accuracy_score(y_test, y_pred),
        "prec": precision_score(y_test, y_pred, zero_division=0),
        "rec": recall_score(y_test, y_pred, zero_division=0),
        "f1": f1_score(y_test, y_pred, zero_division=0),
    }
    return model, scaler, df_clean[FEATURE_COLS].median(), metrics


try:
    model, scaler, medians, metrics = train_model()
except FileNotFoundError:
    st.error("GitHub 저장소에 `물환경수질측정망운영결과DB_2021년_01월.csv` 파일이 함께 올라가 있어야 합니다.")
    st.stop()

# 모델 성능 요약
st.subheader("모델 평가 결과 (테스트 데이터)")
c1, c2, c3, c4 = st.columns(4)
c1.metric("정확도(Accuracy)", f"{metrics['acc']:.3f}")
c2.metric("정밀도(Precision)", f"{metrics['prec']:.3f}")
c3.metric("재현율(Recall)", f"{metrics['rec']:.3f}")
c4.metric("F1-Score", f"{metrics['f1']:.3f}")
st.caption(f"학습 데이터: {metrics['train_len']}행 / 테스트 데이터: {metrics['test_len']}행 (기준: 클로로필-a 15 mg/m³ 이상)")

st.divider()

# 사용자 입력을 통한 실시간 예측
st.subheader("수질 지표 입력 및 조류 발생 예측")
col1, col2 = st.columns(2)

with col1:
    temp = st.number_input("수온 (temp, °C)", value=float(round(medians["temp"], 2)))
    ph_val = st.number_input("pH (ph_val)", value=float(round(medians["ph_val"], 2)))
    do_val = st.number_input("용존산소 (do_val, mg/L)", value=float(round(medians["do_val"], 2)))
    bod_val = st.number_input("BOD (bod_val, mg/L)", value=float(round(medians["bod_val"], 2)))
    cod_val = st.number_input("COD (cod_val, mg/L)", value=float(round(medians["cod_val"], 2)))

with col2:
    ss_val = st.number_input("부유물질 (ss_val, mg/L)", value=float(round(medians["ss_val"], 2)))
    tn_val = st.number_input("총질소 (tn_val, mg/L)", value=float(round(medians["tn_val"], 3)))
    tp_val = st.number_input("총인 (tp_val, mg/L)", value=float(round(medians["tp_val"], 3)))
    ec_value = st.number_input("전기전도도 (ec_value, μS/cm)", value=float(round(medians["ec_value"], 1)))
    toc_val = st.number_input("총유기탄소 (toc_val, mg/L)", value=float(round(medians["toc_val"], 2)))

if st.button("조류 발생 여부 예측하기", type="primary", use_container_width=True):
    input_df = pd.DataFrame(
        [[temp, ph_val, do_val, bod_val, cod_val, ss_val, tn_val, tp_val, ec_value, toc_val]],
        columns=FEATURE_COLS,
    )
    input_scaled = scaler.transform(input_df)
    pred = model.predict(input_scaled)[0]
    prob = model.predict_proba(input_scaled)[0][1] * 100

    if pred == 1:
        st.error(f"예측 결과: 조류 발생 위험 (발생 확률: {prob:.1f}%)")
    else:
        st.success(f"예측 결과: 조류 미발생 / 정상 (발생 확률: {prob:.1f}%)")
