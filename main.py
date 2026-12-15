import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error, mean_absolute_percentage_error

# 페이지 기본 설정
st.set_page_config(
    page_title="다이아몬드 가격 예측 데이터 분석 보고서",
    page_icon="💎",
    layout="wide"
)

# 서열 매핑 및 카테고리 정의
CUT_ORDER = ['Fair', 'Good', 'Very Good', 'Premium', 'Ideal']
COLOR_ORDER = ['J', 'I', 'H', 'G', 'F', 'E', 'D']
CLARITY_ORDER = ['I1', 'SI2', 'SI1', 'VS2', 'VS1', 'VVS2', 'VVS1', 'IF']

CUT_MAP = {v: i + 1 for i, v in enumerate(CUT_ORDER)}
COLOR_MAP = {v: i + 1 for i, v in enumerate(COLOR_ORDER)}
CLARITY_MAP = {v: i + 1 for i, v in enumerate(CLARITY_ORDER)}


@st.cache_data
def load_and_train():
    df = pd.read_csv("diamonds_clean.csv")

    # 범주형 서열 지정 (기준 범주: Fair, J, I1)
    df_cat = df.copy()
    df_cat['cut'] = pd.Categorical(df_cat['cut'], categories=CUT_ORDER, ordered=True)
    df_cat['color'] = pd.Categorical(df_cat['color'], categories=COLOR_ORDER, ordered=True)
    df_cat['clarity'] = pd.Categorical(df_cat['clarity'], categories=CLARITY_ORDER, ordered=True)

    X_ohe = pd.get_dummies(df_cat[['cut', 'color', 'clarity']], drop_first=True, dtype=int)
    X = pd.concat([np.log(df[['carat']]).rename(columns={'carat': 'log_carat'}), X_ohe], axis=1)
    y_log = np.log(df['price'])
    y_orig = df['price']

    # carat 10분위수 층화 분할 (80:20)
    carat_bins = pd.qcut(df['carat'], q=10, labels=False, duplicates='drop')
    X_train, X_test, y_train_log, y_test_log, y_train_orig, y_test_orig = train_test_split(
        X, y_log, y_orig, test_size=0.2, random_state=42, stratify=carat_bins
    )

    model = LinearRegression()
    model.fit(X_train, y_train_log)

    # Duan's Smearing Factor 계산
    train_pred_log = model.predict(X_train)
    smear_factor = float(np.mean(np.exp(y_train_log - train_pred_log)))

    test_pred_log = model.predict(X_test)
    test_pred_usd = np.exp(test_pred_log) * smear_factor

    metrics = {
        "train_n": len(X_train),
        "test_n": len(X_test),
        "smear_factor": smear_factor,
        "intercept": float(model.intercept_),
        "log_r2": r2_score(y_test_log, test_pred_log),
        "log_rmse": np.sqrt(mean_squared_error(y_test_log, test_pred_log)),
        "usd_r2": r2_score(y_test_orig, test_pred_usd),
        "usd_rmse": np.sqrt(mean_squared_error(y_test_orig, test_pred_usd)),
        "usd_mae": mean_absolute_error(y_test_orig, test_pred_usd),
        "usd_mape": mean_absolute_percentage_error(y_test_orig, test_pred_usd) * 100,
    }

    coef_df = pd.DataFrame({
        "변수명": ["Intercept"] + list(X.columns),
        "회귀계수 (β)": [model.intercept_] + list(model.coef_),
        "가격 상승 효과 (%)": [np.nan] + list((np.exp(model.coef_) - 1) * 100)
    })

    eval_df = pd.DataFrame({
        "Actual_USD": y_test_orig.values,
        "Predicted_USD": test_pred_usd,
        "Residual_Log": (y_test_log - test_pred_log).values,
        "carat": df.loc[X_test.index, 'carat'].values,
        "cut": df.loc[X_test.index, 'cut'].values,
        "color": df.loc[X_test.index, 'color'].values,
        "clarity": df.loc[X_test.index, 'clarity'].values
    })

    return df, model, list(X.columns), metrics, coef_df, eval_df


# 사이드바 네비게이션
st.sidebar.title("💎 분석 보고서 목차")
menu = st.sidebar.radio(
    "이동할 섹션을 선택하세요:",
    [
        "1. 데이터 요약 및 전처리",
        "2. 상관관계 및 변수 선택 근거",
        "3. 로그 선형 회귀 모델 결과",
        "4. 다이아몬드 가격 예측 시뮬레이터"
    ]
)

try:
    df, model, feature_cols, metrics, coef_df, eval_df = load_and_train()
    data_loaded = True
except FileNotFoundError:
    data_loaded = False
    st.error("⚠️ `diamonds_clean.csv` 파일을 찾을 수 없습니다. GitHub 저장소 루트에 해당 CSV 파일을 함께 업로드해 주세요.")

st.title("💎 다이아몬드 가격 예측 데이터 분석 보고서")
st.caption("Kaggle Diamonds Dataset 기반 전처리 · 변수 선택 · Log-Log 다중 선형 회귀 분석")
st.divider()

if data_loaded:
    # =========================================================================
    # 섹션 1: 데이터 요약 및 전처리
    # =========================================================================
    if menu == "1. 데이터 요약 및 전처리":
        st.header("1. 데이터 개요 및 전처리 정제 내역")

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("원본 데이터", "53,940 건")
        col2.metric("중복 제거", "-146 건", "0.27% 제거")
        col3.metric("이상치 일괄 삭제", "-22 건", "치수 0 및 극단치")
        col4.metric("최종 정제 데이터", "53,772 건", "보존율 99.69%")

        st.subheader("단계별 전처리 요약")
        prep_table = pd.DataFrame({
            "단계": ["원본 데이터", "1단계: 중복 제거", "2단계: 물리적 이상치 삭제"],
            "처리 기준": [
                "Kaggle diamonds.csv 원본 로드 (10개 변수)",
                "10개 컬럼 값이 완전히 동일한 중복 행 제거",
                "x, y, z 중 0 포함(19건) 및 y>20 또는 z>20 극단 오기입(3건) 일괄 삭제"
            ],
            "제거 건수": ["-", "146건", "22건"],
            "잔여 건수": ["53,940건", "53,794건", "53,772건"]
        })
        st.table(prep_table)

        st.subheader("정제 데이터 기초 통계량 (53,772건)")
        st.dataframe(df.describe().T[['count', 'mean', 'std', 'min', '50%', 'max']].round(3), use_container_width=True)

        col_l, col_r = st.columns(2)
        with col_l:
            fig_price = px.histogram(
                df, x="price", nbins=50,
                title="원본 가격(Price) 분포 (왜도: 1.62, 우측 편향)",
                labels={"price": "Price (USD)"}, color_discrete_sequence=["#2E86C1"]
            )
            st.plotly_chart(fig_price, use_container_width=True)
        with col_r:
            fig_log_price = px.histogram(
                x=np.log(df["price"]), nbins=50,
                title="로그 변환 가격 ln(Price) 분포 (왜도: 0.11, 정규분포 근접)",
                labels={"x": "ln(Price)"}, color_discrete_sequence=["#1ABC9C"]
            )
            st.plotly_chart(fig_log_price, use_container_width=True)

    # =========================================================================
    # 섹션 2: 상관관계 및 변수 선택 근거
    # =========================================================================
    elif menu == "2. 상관관계 및 변수 선택 근거":
        st.header("2. 상관관계 분석 및 독립변수(4C) 선정 근거")

        df_num = df.copy()
        df_num['cut'] = df_num['cut'].map(CUT_MAP)
        df_num['color'] = df_num['color'].map(COLOR_MAP)
        df_num['clarity'] = df_num['clarity'].map(CLARITY_MAP)

        cols_order = ['carat', 'cut', 'color', 'clarity', 'depth', 'table', 'x', 'y', 'z', 'price']
        corr = df_num[cols_order].corr().round(3)

        fig_corr = px.imshow(
            corr, text_auto=True, aspect="auto", color_continuous_scale="RdBu_r", zmin=-1, zmax=1,
            title="전체 변수 간 피어슨 상관계수 히트맵"
        )
        st.plotly_chart(fig_corr, use_container_width=True)

        st.subheader("핵심 분석 결과 및 변수 선택 논리")
        st.markdown("""
        1. **극심한 다중공선성 제거 (`carat` vs `x, y, z`):**
           - 물리적 치수(`x, y, z`)와 무게(`carat`) 간 상관계수가 **0.977 ~ 0.999**에 달하며, 9개 변수를 모두 투입할 경우 `y`의 VIF가 **501.64**, `carat`이 **25.11**로 폭등합니다.
           - **`4C` (`carat`, `cut`, `color`, `clarity`)만 독립변수로 선택하면 최대 VIF가 1.28로 낮아져 다중공선성이 완전히 해소**됩니다.
        2. **심슨의 역설 (등급 변수의 음의 단순 상관계수):**
           - 고중량(`carat`) 표본에 낮은 등급이 집중 분포하여 단순 상관계수는 `color`(-0.172), `clarity`(-0.146), `cut`(-0.052)로 음수를 보이나, 캐럿을 통제한 다중회귀에서는 보석학 서열대로 명확한 양(+)의 가격 상승 효과를 보입니다.
        3. **비등간격 반영을 위한 원-핫 인코딩(One-Hot Encoding):**
           - 보석학 등급은 서열이 존재하지만 등급 간 가격 격차(예: `I1 → SI2` vs `VVS2 → VVS1`)가 일정하지 않으므로, 순서형 정수 인코딩 대신 원-핫 인코딩을 적용해 예측 정확도를 높였습니다.
        """)

        comp_df = pd.DataFrame({
            "모델 및 전처리 조합": [
                "4C (원-핫 인코딩) + ln(carat) → ln(price) [최종 채택]",
                "4C (순서형 인코딩) + ln(carat) → ln(price)",
                "4C (원-핫 인코딩) + 원본 carat → ln(price)",
                "4C (원-핫 인코딩) + 원본 carat → 원본 price"
            ],
            "실제 가격($) R²": ["0.9659", "0.9291", "-379.44 (지수 폭발)", "0.9152"],
            "RMSE ($)": ["$743.83", "$1,049.55", "$76,873.07", "$1,147.81"],
            "MAE ($)": ["$394.62", "$460.10", "$2,617.28", "$798.93"],
            "비고": [
                "가장 안정적이고 높은 예측 정확도 확보",
                "등급 간 비등간격성을 반영하지 못해 오차 증가",
                "고중량 구간에서 지수 함수 폭발 발생",
                "저중량 구간에서 음수($0 미만) 예측 1,021건 발생"
            ]
        })
        st.table(comp_df)

    # =========================================================================
    # 섹션 3: 로그 선형 회귀 모델 결과
    # =========================================================================
    elif menu == "3. 로그 선형 회귀 모델 결과":
        st.header("3. Log-Log 다중 선형 회귀 모델 학습 및 검증 결과")
        st.markdown("- **데이터 분할:** `carat` 10분위수 층화 분할 (Train **80%** `43,017건` : Test **20%** `10,755건`, `random_state=42`)")
        st.markdown(f"- **역변환 보정:** Duan's Smearing Factor = `{metrics['smear_factor']:.6f}` 적용")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("테스트셋 R² (로그 스케일)", f"{metrics['log_r2']:.4f}")
        m2.metric("테스트셋 R² (실제 USD)", f"{metrics['usd_r2']:.4f}")
        m3.metric("테스트셋 RMSE (USD)", f"${metrics['usd_rmse']:,.2f}")
        m4.metric("테스트셋 MAE / MAPE", f"${metrics['usd_mae']:,.2f} ({metrics['usd_mape']:.2f}%)")

        col_a, col_b = st.columns([1.1, 1.2])
        with col_a:
            st.subheader("학습된 회귀 계수 및 가격 상승 효과")
            st.dataframe(
                coef_df.style.format({"회귀계수 (β)": "{:.4f}", "가격 상승 효과 (%)": "{:+.2f}%"}),
                use_container_width=True, height=520
            )

        with col_b:
            st.subheader("테스트셋 실제 가격 vs 예측 가격 산점도")
            sample_eval = eval_df.sample(n=2000, random_state=42)
            fig_scatter = px.scatter(
                sample_eval, x="Actual_USD", y="Predicted_USD", opacity=0.45,
                labels={"Actual_USD": "실제 가격 ($)", "Predicted_USD": "예측 가격 ($)"},
                title="실제 vs 예측 가격 비교 (테스트셋 2,000건 샘플)"
            )
            max_val = max(sample_eval["Actual_USD"].max(), sample_eval["Predicted_USD"].max())
            fig_scatter.add_trace(
                go.Scatter(x=[0, max_val], y=[0, max_val], mode="lines", name="기준선 (y=x)", line=dict(color="red", dash="dash"))
            )
            st.plotly_chart(fig_scatter, use_container_width=True)

    # =========================================================================
    # 섹션 4: 다이아몬드 가격 예측 시뮬레이터
    # =========================================================================
    elif menu == "4. 다이아몬드 가격 예측 시뮬레이터":
        st.header("4. 4C 기반 다이아몬드 적정 가격 예측 시뮬레이터")
        st.markdown("학습된 Log-Log 다중 선형 회귀 모델을 사용하여 다이아몬드의 4C 스펙별 예상 시장 가격을 계산합니다.")

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            in_carat = st.number_input("무게 (Carat)", min_value=0.20, max_value=5.01, value=1.00, step=0.01)
        with c2:
            in_cut = st.selectbox("커팅 등급 (Cut)", options=CUT_ORDER, index=4)
        with c3:
            in_color = st.selectbox("색상 등급 (Color)", options=COLOR_ORDER, index=3)
        with c4:
            in_clarity = st.selectbox("투명도 등급 (Clarity)", options=CLARITY_ORDER, index=3)

        # 입력 벡터 생성
        input_dict = {col: 0 for col in feature_cols}
        input_dict['log_carat'] = np.log(in_carat)

        if f"cut_{in_cut}" in input_dict:
            input_dict[f"cut_{in_cut}"] = 1
        if f"color_{in_color}" in input_dict:
            input_dict[f"color_{in_color}"] = 1
        if f"clarity_{in_clarity}" in input_dict:
            input_dict[f"clarity_{in_clarity}"] = 1

        input_df = pd.DataFrame([input_dict])[feature_cols]
        pred_log = model.predict(input_df)[0]
        pred_price = np.exp(pred_log) * metrics['smear_factor']

        # 로그 스케일 RMSE 기반 대략적 신뢰 구간 (±1 RMSE)
        low_price = np.exp(pred_log - metrics['log_rmse']) * metrics['smear_factor']
        high_price = np.exp(pred_log + metrics['log_rmse']) * metrics['smear_factor']

        st.divider()
        res1, res2, res3 = st.columns(3)
        res1.metric("예측 적정 가격 (USD)", f"${pred_price:,.2f}")
        res2.metric("예상 오차 범위 (±1σ 구간)", f"${low_price:,.0f} ~ ${high_price:,.0f}")
        res3.metric("캐럿당 단가 ($/ct)", f"${pred_price / in_carat:,.2f}")

        # 동일 스펙에서 캐럿 변화에 따른 가격 곡선 시각화
        carat_range = np.linspace(0.2, 3.0, 60)
        sim_rows = []
        for c_val in carat_range:
            row = input_dict.copy()
            row['log_carat'] = np.log(c_val)
            sim_rows.append(row)
        sim_df = pd.DataFrame(sim_rows)[feature_cols]
        sim_prices = np.exp(model.predict(sim_df)) * metrics['smear_factor']

        fig_curve = px.line(
            x=carat_range, y=sim_prices,
            labels={"x": "Carat (무게)", "y": "예측 가격 (USD)"},
            title=f"선택 등급({in_cut} / {in_color} / {in_clarity}) 기준 캐럿별 가격 상승 곡선"
        )
        fig_curve.add_trace(
            go.Scatter(
                x=[in_carat], y=[pred_price], mode="markers+text",
                text=[f"현재 선택 (${pred_price:,.0f})"], textposition="top left",
                marker=dict(color="red", size=12), name="현재 선택 스펙"
            )
        )
        st.plotly_chart(fig_curve, use_container_width=True)
