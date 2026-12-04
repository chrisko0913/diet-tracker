import datetime
import json
import re
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from PIL import Image, ImageOps
from google import genai
from google.genai import types

# --- 頁面基本設定 ---
st.set_page_config(
    page_title="AI 飲食熱量與營養素紀錄器",
    page_icon="🥗",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- 客製化 CSS 美化（支援淺色與深色模式自動適配） ---
CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;500;700;800&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', 'Noto Sans TC', sans-serif;
}

.block-container {
    padding-top: 1.6rem;
    padding-bottom: 3rem;
    max-width: 1200px;
}

/* 頂部漸層橫幅 */
.hero-banner {
    background: linear-gradient(135deg, #064E3B 0%, #0F766E 55%, #10B981 100%);
    padding: 1.6rem 2rem;
    border-radius: 20px;
    color: #FFFFFF;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 1rem;
    box-shadow: 0 12px 30px rgba(6, 78, 59, 0.22);
    margin-bottom: 1.4rem;
}
.hero-title {
    font-size: 1.75rem;
    font-weight: 800;
    margin: 0;
    letter-spacing: -0.02em;
    color: #FFFFFF;
}
.hero-sub {
    font-size: 0.92rem;
    margin: 0.35rem 0 0 0;
    color: rgba(255, 255, 255, 0.88);
}
.hero-badges {
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 0.45rem;
}
.hero-pill {
    background: rgba(255, 255, 255, 0.16);
    border: 1px solid rgba(255, 255, 255, 0.28);
    backdrop-filter: blur(8px);
    padding: 0.35rem 0.9rem;
    border-radius: 999px;
    font-size: 0.83rem;
    font-weight: 600;
    color: #FFFFFF;
}

/* KPI 營養卡片網格 */
.kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 1rem;
    margin: 0.6rem 0 1.4rem 0;
}
@media (max-width: 900px) {
    .kpi-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}
.kpi-card {
    background: var(--secondary-background-color);
    border: 1px solid rgba(128, 128, 128, 0.18);
    border-radius: 16px;
    padding: 1.15rem 1.25rem;
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.04);
    transition: transform 0.18s ease, box-shadow 0.18s ease;
}
.kpi-card:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 22px rgba(0, 0, 0, 0.08);
}
.kpi-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 0.45rem;
}
.kpi-label {
    font-size: 0.85rem;
    font-weight: 600;
    opacity: 0.78;
}
.kpi-tag {
    font-size: 0.74rem;
    font-weight: 700;
    padding: 0.18rem 0.55rem;
    border-radius: 999px;
}
.kpi-val {
    font-size: 1.65rem;
    font-weight: 800;
    line-height: 1.2;
    margin-bottom: 0.15rem;
}
.kpi-target {
    font-size: 0.78rem;
    opacity: 0.7;
    margin-bottom: 0.65rem;
}
.kpi-bar-bg {
    width: 100%;
    height: 7px;
    border-radius: 999px;
    background: rgba(128, 128, 128, 0.2);
    overflow: hidden;
}
.kpi-bar-fill {
    height: 100%;
    border-radius: 999px;
    transition: width 0.35s ease;
}

/* 側邊欄 TDEE 結果卡片 */
.tdee-box {
    background: rgba(16, 185, 129, 0.11);
    border: 1px solid rgba(16, 185, 129, 0.38);
    border-radius: 14px;
    padding: 0.9rem 1rem;
    margin-top: 0.65rem;
}
.tdee-row {
    display: flex;
    justify-content: space-between;
    font-size: 0.84rem;
    margin-bottom: 0.28rem;
}
.tdee-highlight {
    font-size: 1.05rem;
    font-weight: 800;
    color: #059669;
    margin-top: 0.4rem;
    padding-top: 0.45rem;
    border-top: 1px dashed rgba(16, 185, 129, 0.4);
}

/* 分頁籤與按鈕美化 */
.stTabs [data-baseweb="tab-list"] {
    gap: 8px !important;
    background-color: var(--secondary-background-color) !important;
    padding: 6px !important;
    border-radius: 14px !important;
    border: 1px solid rgba(128, 128, 128, 0.16) !important;
    width: fit-content !important;
}
.stTabs [data-baseweb="tab-highlight"],
.stTabs [data-baseweb="tab-border"] {
    display: none !important;
}
.stTabs button[data-baseweb="tab"] {
    height: auto !important;
    padding: 8px 18px !important;
    border-radius: 10px !important;
    border: none !important;
    background-color: transparent !important;
    transition: all 0.2s ease !important;
}
.stTabs button[data-baseweb="tab"] p {
    font-size: 0.92rem !important;
    font-weight: 600 !important;
    margin: 0 !important;
}
.stTabs button[data-baseweb="tab"]:hover {
    background-color: rgba(16, 185, 129, 0.1) !important;
}
.stTabs button[data-baseweb="tab"][aria-selected="true"] {
    background: linear-gradient(135deg, #0F766E 0%, #10B981 100%) !important;
    box-shadow: 0 4px 10px rgba(16, 185, 129, 0.26) !important;
}
.stTabs button[data-baseweb="tab"][aria-selected="true"] p {
    color: #FFFFFF !important;
    font-weight: 700 !important;
}
div.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #0D9488 0%, #10B981 100%);
    border: none;
    border-radius: 12px;
    font-weight: 700;
    padding: 0.55rem 1.1rem;
    color: #FFFFFF;
    box-shadow: 0 4px 12px rgba(16, 185, 129, 0.25);
}
div.stButton > button[kind="primary"]:hover {
    filter: brightness(1.06);
}
div.stButton > button {
    border-radius: 10px;
    font-weight: 600;
}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# --- 常數定義 ---
COLUMNS = ["日期", "餐別", "品項", "熱量(kcal)", "蛋白質(g)", "碳水(g)", "脂肪(g)"]
MEAL_TYPES = ["早餐", "午餐", "晚餐", "點心/飲品"]
GEMINI_MODELS = ["gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.0-flash", "gemini-2.5-flash"]
ACTIVITY_MAP = {
    "久坐少動（辦公室 / 少運動）": 1.2,
    "輕度活動（每週運動 1–3 天）": 1.375,
    "中度活動（每週運動 3–5 天）": 1.55,
    "高度活動（每週運動 6–7 天）": 1.725,
}

GOAL_PHASE_MAP = {
    "減脂模式（TDEE - 300 kcal）": (-300, 2.0, "減脂"),
    "維持體重（等於 TDEE）": (0, 1.6, "維持"),
    "增肌模式（TDEE + 250 kcal）": (250, 1.8, "增肌"),
}


# --- 模組一：狀態初始化與資料處理 ---
def init_state():
    defaults = {
        "records": pd.DataFrame(columns=COLUMNS),
        "kcal_goal": 2000,
        "protein_goal": 130,
        "carb_goal": 200,
        "fat_goal": 60,
        "bmr_val": 1650,
        "tdee_val": 2300,
        "goal_mode_label": "TDEE 自動連動（減脂）",
        "ai_draft": None,
        "ai_summary": "",
        "ai_text_input": "",
        "user_api_key": "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def set_ai_example(example_text):
    st.session_state.ai_text_input = example_text


def get_api_key():
    """優先讀取 Streamlit Secrets，避免金鑰硬寫在程式碼內"""
    try:
        key = st.secrets.get("GEMINI_API_KEY", "")
        if key:
            return str(key).strip(), "secrets"
    except Exception:
        pass
    user_key = st.session_state.get("user_api_key", "").strip()
    if user_key:
        return user_key, "sidebar"
    return "", "none"


def append_records_batch(rows_list):
    new_df = pd.DataFrame(rows_list, columns=COLUMNS)
    if st.session_state.records.empty:
        st.session_state.records = new_df
    else:
        st.session_state.records = pd.concat(
            [st.session_state.records, new_df], ignore_index=True
        )


def calculate_tdee_and_macros(gender, weight_kg, height_cm, age, activity_factor, phase_key):
    """Mifflin-St Jeor 公式計算 BMR、TDEE 並自動分配每日熱量與三大營養素目標"""
    base = 10 * weight_kg + 6.25 * height_cm - 5 * age
    bmr = round(base + 5 if gender == "男性" else base - 161)
    tdee = round(bmr * activity_factor)

    kcal_offset, pro_per_kg, short_tag = GOAL_PHASE_MAP[phase_key]
    target_kcal = max(1200, round((tdee + kcal_offset) / 10) * 10)
    target_pro = max(50, round(weight_kg * pro_per_kg))
    target_fat = max(30, round((target_kcal * 0.25) / 9))
    rem_kcal = target_kcal - (target_pro * 4) - (target_fat * 9)
    target_carb = max(50, round(rem_kcal / 4))

    return bmr, tdee, target_kcal, target_pro, target_carb, target_fat, short_tag


def generate_sample_data():
    """產生近 7 天的示範飲食紀錄，方便展示與驗收"""
    today = datetime.date.today()
    sample_templates = [
        ("早餐", "無糖高纖豆漿 400ml + 茶葉蛋 2 顆", 310, 28, 12, 16),
        ("午餐", "舒肥雞胸健康餐盒（半飯）", 480, 41, 40, 16),
        ("點心/飲品", "乳清蛋白 1 匙（泡水）", 120, 24, 3, 1.5),
        ("晚餐", "薄鹽烤鯖魚飯（少飯）+ 燙青菜", 685, 36, 62, 30),
    ]
    rows = []
    offsets = [-90, 150, -40, 230, -110, 80, -25]
    for i in range(6, -1, -1):
        d = (today - datetime.timedelta(days=i)).strftime("%Y-%m-%d")
        delta = offsets[6 - i]
        for meal, item, kcal, pro, carb, fat in sample_templates:
            extra_kcal = delta if meal == "晚餐" else 0
            extra_pro = round(delta / 35, 1) if meal == "晚餐" else 0
            rows.append(
                [
                    d,
                    meal,
                    item,
                    max(0.0, float(kcal + extra_kcal)),
                    max(0.0, float(pro + extra_pro)),
                    float(carb),
                    float(fat),
                ]
            )
    return pd.DataFrame(rows, columns=COLUMNS)


def validate_and_clean_csv(raw_df):
    missing = [col for col in COLUMNS if col not in raw_df.columns]
    if missing:
        return None, f"CSV 缺少必要欄位：{', '.join(missing)}"

    df = raw_df[COLUMNS].copy()
    df["日期"] = pd.to_datetime(df["日期"], errors="coerce").dt.strftime("%Y-%m-%d")
    if df["日期"].isna().any():
        return None, "「日期」欄位包含無法解析的格式，請確認格式為 YYYY-MM-DD。"

    df["餐別"] = df["餐別"].fillna("點心/飲品").astype(str)
    df["品項"] = df["品項"].fillna("未命名餐點").astype(str).str.strip()

    for col in ["熱量(kcal)", "蛋白質(g)", "碳水(g)", "脂肪(g)"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0).clip(lower=0.0)

    return df.reset_index(drop=True), None


# --- 模組二：Gemini AI 多模態辨識核心 ---
def analyze_food_with_gemini(api_key, text_desc, pil_image=None):
    client = genai.Client(api_key=api_key)

    prompt = (
        "你是專業的台灣營養師。請依據使用者提供的食物照片與文字說明，拆解出每一樣食物，"
        "並以台灣常見外食份量估算熱量與三大營養素。\n"
        "請嚴格回傳 JSON 格式（不要有多餘說明文字），結構如下：\n"
        "{\n"
        '  "summary": "一句簡短營養點評（繁體中文，40字內）",\n'
        '  "items": [\n'
        "    {\n"
        '      "品項": "食物名稱與份量說明",\n'
        '      "熱量(kcal)": 450,\n'
        '      "蛋白質(g)": 30.0,\n'
        '      "碳水(g)": 45.0,\n'
        '      "脂肪(g)": 15.0\n'
        "    }\n"
        "  ]\n"
        "}\n"
        "規則：所有數值必須為非負數字；若使用者有寫「半飯、少飯、無糖、微糖、去皮」等客製條件，請務必反映在估算結果中。"
    )
    if text_desc.strip():
        prompt += f"\n\n使用者文字說明：{text_desc.strip()}"

    contents = [prompt]
    if pil_image is not None:
        contents.append(pil_image)

    last_err = None
    response = None
    used_model = None

    for model_name in GEMINI_MODELS:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.2,
                ),
            )
            used_model = model_name
            break
        except Exception as e:
            err_str = str(e)
            last_err = e
            if "404" in err_str or "NOT_FOUND" in err_str or "not found" in err_str.lower():
                continue
            raise e

    if response is None:
        raise RuntimeError(f"無法連線至可用的 Gemini 模型，最後錯誤：{last_err}")

    raw_text = (response.text or "").strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text, flags=re.IGNORECASE).strip()
    data = json.loads(cleaned)

    items = data.get("items", [])
    if not items:
        raise ValueError("AI 未辨識出任何食物品項，請補充更清楚的照片或文字描述。")

    parsed_rows = []
    for it in items:
        parsed_rows.append(
            {
                "品項": str(it.get("品項", "未命名食物")).strip(),
                "熱量(kcal)": max(0.0, round(float(it.get("熱量(kcal)", 0)), 1)),
                "蛋白質(g)": max(0.0, round(float(it.get("蛋白質(g)", 0)), 1)),
                "碳水(g)": max(0.0, round(float(it.get("碳水(g)", 0)), 1)),
                "脂肪(g)": max(0.0, round(float(it.get("脂肪(g)", 0)), 1)),
            }
        )

    summary = str(data.get("summary", "")).strip()
    return pd.DataFrame(parsed_rows), summary, used_model


# --- 啟動初始化 ---
init_state()
if "toast_msg" in st.session_state:
    st.toast(st.session_state.pop("toast_msg"))

api_key, key_source = get_api_key()

# ==================== 側邊欄：TDEE 自動連動、金鑰與資料管理 ====================
with st.sidebar:
    st.markdown("### 🎯 每日熱量與營養目標")
    goal_mode = st.radio(
        "目標設定方式",
        ["⚡ 自動依 TDEE 計算套用", "✏️ 手動自訂數值"],
        label_visibility="collapsed",
    )

    if goal_mode == "⚡ 自動依 TDEE 計算套用":
        c_g, c_a = st.columns(2)
        gender = c_g.selectbox("性別", ["男性", "女性"])
        age = c_a.number_input("年齡", min_value=12, max_value=100, value=20, step=1)

        c_h, c_w = st.columns(2)
        height_cm = c_h.number_input("身高 (cm)", min_value=120.0, max_value=220.0, value=175.0, step=0.5)
        weight_kg = c_w.number_input("體重 (kg)", min_value=30.0, max_value=200.0, value=70.0, step=0.5)

        act_label = st.selectbox("日常活動量", list(ACTIVITY_MAP.keys()), index=2)
        phase_label = st.selectbox("飲食目標階段", list(GOAL_PHASE_MAP.keys()), index=0)

        # 即時計算並直接自動寫入系統目標
        bmr, tdee, t_kcal, t_pro, t_carb, t_fat, short_tag = calculate_tdee_and_macros(
            gender, weight_kg, height_cm, age, ACTIVITY_MAP[act_label], phase_label
        )
        st.session_state.bmr_val = bmr
        st.session_state.tdee_val = tdee
        st.session_state.kcal_goal = t_kcal
        st.session_state.protein_goal = t_pro
        st.session_state.carb_goal = t_carb
        st.session_state.fat_goal = t_fat
        st.session_state.goal_mode_label = f"TDEE 自動套用・{short_tag}"

        tdee_html = (
            '<div class="tdee-box">'
            f'<div class="tdee-row"><span>基礎代謝 BMR</span><strong>{bmr:,} kcal</strong></div>'
            f'<div class="tdee-row"><span>每日總消耗 TDEE</span><strong>{tdee:,} kcal</strong></div>'
            f'<div class="tdee-highlight">✅ 已套用目標：{t_kcal:,} kcal</div>'
            f'<div style="font-size:0.78rem;opacity:0.85;margin-top:0.25rem;">'
            f'蛋白 {t_pro}g ｜ 碳水 {t_carb}g ｜ 脂肪 {t_fat}g</div>'
            '</div>'
        )
        st.markdown(tdee_html, unsafe_allow_html=True)
    else:
        st.session_state.kcal_goal = st.number_input(
            "每日熱量目標 (kcal)", min_value=500, max_value=6000, value=int(st.session_state.kcal_goal), step=50
        )
        st.session_state.protein_goal = st.number_input(
            "每日蛋白質目標 (g)", min_value=20, max_value=400, value=int(st.session_state.protein_goal), step=5
        )
        st.session_state.carb_goal = st.number_input(
            "每日碳水目標 (g)", min_value=20, max_value=800, value=int(st.session_state.carb_goal), step=10
        )
        st.session_state.fat_goal = st.number_input(
            "每日脂肪目標 (g)", min_value=10, max_value=250, value=int(st.session_state.fat_goal), step=5
        )
        st.session_state.goal_mode_label = "手動自訂目標"

    st.divider()
    st.markdown("### 🤖 AI 辨識引擎")
    if key_source == "secrets":
        st.success("已透過雲端 Secrets 啟用 Gemini AI")
    else:
        st.session_state.user_api_key = st.text_input(
            "輸入 Gemini API Key",
            value=st.session_state.user_api_key,
            type="password",
            help="建議部署於 Streamlit Cloud 後設定至 Secrets (GEMINI_API_KEY)。",
        )
        if key_source == "sidebar":
            st.success("已填入臨時 API Key")
        else:
            st.caption("填入 API Key 即可啟用拍照與一句話營養分析。")

    st.divider()
    st.markdown("### 💾 資料備份與範例")

    if st.button("📥 載入 7 天範例資料", use_container_width=True):
        st.session_state.records = generate_sample_data()
        st.session_state.toast_msg = "已載入 7 天範例飲食資料！"
        st.rerun()

    if not st.session_state.records.empty:
        csv_bytes = st.session_state.records.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="⬇️ 匯出 CSV 備份檔",
            data=csv_bytes,
            file_name=f"diet_log_{datetime.date.today().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            use_container_width=True,
        )

    uploaded = st.file_uploader("上傳先前匯出的 CSV 續記", type=["csv"])
    if uploaded is not None:
        try:
            raw_df = pd.read_csv(uploaded)
            cleaned_df, err = validate_and_clean_csv(raw_df)
            if err:
                st.error(err)
            else:
                c_rep, c_mer = st.columns(2)
                if c_rep.button("覆蓋匯入", use_container_width=True):
                    st.session_state.records = cleaned_df
                    st.session_state.toast_msg = f"已匯入 {len(cleaned_df)} 筆紀錄（覆蓋原資料）！"
                    st.rerun()
                if c_mer.button("合併匯入", use_container_width=True):
                    if st.session_state.records.empty:
                        st.session_state.records = cleaned_df
                    else:
                        st.session_state.records = pd.concat(
                            [st.session_state.records, cleaned_df], ignore_index=True
                        )
                    st.session_state.toast_msg = f"已合併新增 {len(cleaned_df)} 筆紀錄！"
                    st.rerun()
        except Exception as e:
            st.error(f"讀取 CSV 失敗：{e}")

    if st.button("🗑️ 清空所有紀錄", use_container_width=True):
        st.session_state.records = pd.DataFrame(columns=COLUMNS)
        st.session_state.ai_draft = None
        st.session_state.toast_msg = "已清空所有飲食紀錄。"
        st.rerun()


# ==================== 主畫面頂部：漸層橫幅與 KPI 營養卡片 ====================
hero_html = (
    '<div class="hero-banner">'
    '<div>'
    '<div class="hero-title">🥗 AI 飲食熱量與營養素紀錄器</div>'
    '<div class="hero-sub">拍照或一句話自動拆解營養素・TDEE 目標即時連動・互動式飲食趨勢分析</div>'
    '</div>'
    '<div class="hero-badges">'
    f'<div class="hero-pill">⚡ {st.session_state.goal_mode_label}</div>'
    f'<div class="hero-pill">🎯 每日目標 {st.session_state.kcal_goal:,} kcal ｜ 蛋白質 {st.session_state.protein_goal} g</div>'
    '</div>'
    '</div>'
)
st.markdown(hero_html, unsafe_allow_html=True)

date_col, status_col = st.columns([1, 2.8], vertical_alignment="bottom")
with date_col:
    view_date = st.date_input("📅 檢視與紀錄日期", value=datetime.date.today())
view_date_str = view_date.strftime("%Y-%m-%d")

df_all = st.session_state.records
df_day = df_all[df_all["日期"] == view_date_str] if not df_all.empty else pd.DataFrame(columns=COLUMNS)

day_kcal = float(df_day["熱量(kcal)"].sum())
day_pro = float(df_day["蛋白質(g)"].sum())
day_carb = float(df_day["碳水(g)"].sum())
day_fat = float(df_day["脂肪(g)"].sum())

kcal_goal = max(1, st.session_state.kcal_goal)
pro_goal = max(1, st.session_state.protein_goal)
carb_goal = max(1, st.session_state.carb_goal)
fat_goal = max(1, st.session_state.fat_goal)

kcal_rem = kcal_goal - day_kcal
kcal_pct = min(day_kcal / kcal_goal * 100, 100)
pro_pct_raw = day_pro / pro_goal * 100
pro_pct = min(pro_pct_raw, 100)
carb_pct = min(day_carb / carb_goal * 100, 100)
fat_pct = min(day_fat / fat_goal * 100, 100)

with status_col:
    if day_kcal > kcal_goal:
        st.warning(f"⚠️ {view_date_str} 熱量已超出 TDEE 目標 {abs(kcal_rem):,.0f} kcal，建議下一餐選擇高蛋白低脂餐點。")
    elif day_pro >= pro_goal and day_kcal > 0:
        st.success(f"🎉 太棒了！{view_date_str} 蛋白質已達標（{day_pro:.1f}g），且熱量維持在目標額度內。")
    elif day_kcal == 0:
        st.info(f"✨ {view_date_str} 尚未登錄餐點，可在下方直接拍照／打一句話讓 AI 幫你估算，或從左側載入 7 天範例資料。")

kcal_badge_bg = "rgba(239, 68, 68, 0.14)" if kcal_rem < 0 else "rgba(16, 185, 129, 0.14)"
kcal_badge_fg = "#DC2626" if kcal_rem < 0 else "#059669"
kcal_badge_txt = f"超出 {abs(kcal_rem):,.0f}" if kcal_rem < 0 else f"剩餘 {kcal_rem:,.0f}"
kcal_bar_color = "#EF4444" if kcal_rem < 0 else "#10B981"

kpi_html = (
    '<div class="kpi-grid">'
    '<div class="kpi-card">'
    '<div class="kpi-top">'
    '<span class="kpi-label">🔥 今日攝取熱量</span>'
    f'<span class="kpi-tag" style="background:{kcal_badge_bg};color:{kcal_badge_fg};">{kcal_badge_txt}</span>'
    '</div>'
    f'<div class="kpi-val">{day_kcal:,.0f} <span style="font-size:0.9rem;font-weight:600;opacity:0.65;">kcal</span></div>'
    f'<div class="kpi-target">目標 {kcal_goal:,} kcal（{day_kcal / kcal_goal * 100:.0f}%）</div>'
    f'<div class="kpi-bar-bg"><div class="kpi-bar-fill" style="width:{kcal_pct:.1f}%;background:{kcal_bar_color};"></div></div>'
    '</div>'
    '<div class="kpi-card">'
    '<div class="kpi-top">'
    '<span class="kpi-label">🥩 蛋白質</span>'
    f'<span class="kpi-tag" style="background:rgba(13,148,136,0.14);color:#0D9488;">{pro_pct_raw:.0f}%</span>'
    '</div>'
    f'<div class="kpi-val">{day_pro:.1f} <span style="font-size:0.9rem;font-weight:600;opacity:0.65;">g</span></div>'
    f'<div class="kpi-target">目標 {pro_goal} g（還差 {max(0.0, pro_goal - day_pro):.1f} g）</div>'
    f'<div class="kpi-bar-bg"><div class="kpi-bar-fill" style="width:{pro_pct:.1f}%;background:#0D9488;"></div></div>'
    '</div>'
    '<div class="kpi-card">'
    '<div class="kpi-top">'
    '<span class="kpi-label">🍚 碳水化合物</span>'
    f'<span class="kpi-tag" style="background:rgba(245,158,11,0.14);color:#D97706;">{day_carb / carb_goal * 100:.0f}%</span>'
    '</div>'
    f'<div class="kpi-val">{day_carb:.1f} <span style="font-size:0.9rem;font-weight:600;opacity:0.65;">g</span></div>'
    f'<div class="kpi-target">建議額度 {carb_goal} g</div>'
    f'<div class="kpi-bar-bg"><div class="kpi-bar-fill" style="width:{carb_pct:.1f}%;background:#F59E0B;"></div></div>'
    '</div>'
    '<div class="kpi-card">'
    '<div class="kpi-top">'
    '<span class="kpi-label">🥑 脂肪</span>'
    f'<span class="kpi-tag" style="background:rgba(249,115,22,0.14);color:#EA580C;">{day_fat / fat_goal * 100:.0f}%</span>'
    '</div>'
    f'<div class="kpi-val">{day_fat:.1f} <span style="font-size:0.9rem;font-weight:600;opacity:0.65;">g</span></div>'
    f'<div class="kpi-target">建議額度 {fat_goal} g</div>'
    f'<div class="kpi-bar-bg"><div class="kpi-bar-fill" style="width:{fat_pct:.1f}%;background:#F97316;"></div></div>'
    '</div>'
    '</div>'
)
st.markdown(kpi_html, unsafe_allow_html=True)

# ==================== 主功能四大分頁 ====================
tab_ai, tab_manual, tab_chart, tab_history = st.tabs(
    ["🤖 AI 拍照 / 一句話紀錄", "✍️ 手動自訂輸入", "📊 趨勢圖表與分析", "📋 歷史明細管理"]
)

# -------------------- Tab 1：AI 拍照 / 一句話自動估算 --------------------
with tab_ai:
    ai_col1, ai_col2 = st.columns([1.15, 1], gap="large")

    with ai_col1:
        st.markdown("#### 📸 輸入餐點照片或一句話描述")
        ai_meal = st.selectbox("選擇餐別", MEAL_TYPES, key="ai_meal")

        st.caption("💡 快速試試範例描述：")
        ex1, ex2, ex3 = st.columns(3)
        ex1.button(
            "🍱 雞胸餐盒半飯",
            use_container_width=True,
            on_click=set_ai_example,
            args=("舒肥雞胸肉健康餐盒半飯、一顆茶葉蛋、大杯無糖綠茶",),
        )
        ex2.button(
            "🍣 迴轉壽司",
            use_container_width=True,
            on_click=set_ai_example,
            args=("鮭魚握壽司4貫、炙燒鮭魚肚2貫、茶碗蒸1碗",),
        )
        ex3.button(
            "🍔 速食＋Zero",
            use_container_width=True,
            on_click=set_ai_example,
            args=("雙層牛肉吉事堡、6塊麥克雞塊、中杯Zero可樂",),
        )

        ai_text = st.text_area(
            "你吃了什麼？（可單獨打字，或搭配照片補充半飯／無糖等細節）",
            key="ai_text_input",
            placeholder="例如：雞胸肉餐盒半飯、無糖豆漿一瓶、乳清蛋白一匙",
            height=96,
        )

        ai_img_file = st.file_uploader(
            "上傳食物照片（支援 JPG / PNG / WebP，可選填）",
            type=["jpg", "jpeg", "png", "webp"],
        )

        pil_img = None
        if ai_img_file is not None:
            try:
                pil_img = ImageOps.exif_transpose(Image.open(ai_img_file)).convert("RGB")
                st.image(pil_img, caption="待辨識食物照片", width=320)
            except Exception as e:
                st.error(f"圖片讀取失敗：{e}")

        if st.button("✨ 開始 AI 營養估算", type="primary", use_container_width=True):
            if not api_key:
                st.error("尚未設定 Gemini API Key！請於左側邊欄填入，或在 Streamlit Cloud Secrets 設定 GEMINI_API_KEY。")
            elif not ai_text.strip() and pil_img is None:
                st.error("請至少輸入「文字描述」或上傳「食物照片」其中一項。")
            else:
                with st.spinner("Gemini AI 正在辨識食物份量與估算三大營養素..."):
                    try:
                        df_est, summary, used_model = analyze_food_with_gemini(api_key, ai_text, pil_img)
                        st.session_state.ai_draft = df_est
                        st.session_state.ai_summary = f"{summary}（{used_model}）" if summary else f"分析完成（{used_model}）"
                    except Exception as e:
                        st.error(f"AI 分析失敗：{e}")

    with ai_col2:
        st.markdown("#### 🔍 AI 估算預覽與微調")
        if st.session_state.ai_draft is None:
            st.info(
                "在左側輸入一句話或上傳餐點照片並點擊「開始 AI 營養估算」，拆解後的營養明細會顯示在這裡。\n\n"
                "寫入紀錄前，你可以直接點擊表格任意數值進行微調。"
            )
        else:
            if st.session_state.ai_summary:
                st.success(f"💡 {st.session_state.ai_summary}")

            edited_draft = st.data_editor(
                st.session_state.ai_draft,
                num_rows="dynamic",
                use_container_width=True,
                key="ai_draft_editor",
            )

            est_k = pd.to_numeric(edited_draft["熱量(kcal)"], errors="coerce").fillna(0).sum()
            est_p = pd.to_numeric(edited_draft["蛋白質(g)"], errors="coerce").fillna(0).sum()
            est_c = pd.to_numeric(edited_draft["碳水(g)"], errors="coerce").fillna(0).sum()
            est_f = pd.to_numeric(edited_draft["脂肪(g)"], errors="coerce").fillna(0).sum()
            st.caption(
                f"本次小計：**{len(edited_draft)}** 項 ｜ "
                f"熱量 **{est_k:.0f} kcal** ｜ 蛋白 **{est_p:.1f}g** ｜ 碳水 **{est_c:.1f}g** ｜ 脂肪 **{est_f:.1f}g**"
            )

            b_save, b_clear = st.columns(2)
            if b_save.button("✅ 確認並加入今日紀錄", type="primary", use_container_width=True):
                rows_to_add = []
                for _, r in edited_draft.iterrows():
                    name = str(r.get("品項", "")).strip()
                    if not name:
                        continue
                    rows_to_add.append(
                        [
                            view_date_str,
                            ai_meal,
                            name,
                            max(0.0, float(pd.to_numeric(r.get("熱量(kcal)", 0), errors="coerce") or 0)),
                            max(0.0, float(pd.to_numeric(r.get("蛋白質(g)", 0), errors="coerce") or 0)),
                            max(0.0, float(pd.to_numeric(r.get("碳水(g)", 0), errors="coerce") or 0)),
                            max(0.0, float(pd.to_numeric(r.get("脂肪(g)", 0), errors="coerce") or 0)),
                        ]
                    )
                if not rows_to_add:
                    st.error("沒有有效的品項可寫入，請確認品項名稱未留白。")
                else:
                    append_records_batch(rows_to_add)
                    st.session_state.ai_draft = None
                    st.session_state.ai_summary = ""
                    st.session_state.toast_msg = f"已加入 {len(rows_to_add)} 筆紀錄至 {view_date_str}！"
                    st.rerun()

            if b_clear.button("✖️ 清除重來", use_container_width=True):
                st.session_state.ai_draft = None
                st.session_state.ai_summary = ""
                st.rerun()

    st.divider()
    st.markdown(f"#### 📌 {view_date_str} 飲食明細")
    if df_day.empty:
        st.caption("這一天還沒有紀錄。")
    else:
        st.dataframe(df_day.reset_index(drop=True), use_container_width=True)


# -------------------- Tab 2：手動自訂輸入 --------------------
with tab_manual:
    st.markdown("#### ✍️ 手動輸入精準營養標示")
    st.caption("適合已有明確營養標示的包裝食品或自煮秤重；若熱量留 0，系統會自動依 4-4-9 公式換算。")

    with st.form("custom_meal_form", clear_on_submit=True):
        f_c1, f_c2 = st.columns(2)
        f_date = f_c1.date_input("日期", value=view_date)
        f_meal = f_c2.selectbox("餐別", MEAL_TYPES)
        f_item = st.text_input("餐點品項名稱", placeholder="例如：自煮嫩煎雞腿排 180g＋燙花椰菜")

        n1, n2, n3, n4 = st.columns(4)
        f_kcal = n1.number_input("熱量 (kcal，填 0 自動換算)", min_value=0.0, max_value=5000.0, value=0.0, step=10.0)
        f_pro = n2.number_input("蛋白質 (g)", min_value=0.0, max_value=300.0, value=0.0, step=1.0)
        f_carb = n3.number_input("碳水 (g)", min_value=0.0, max_value=500.0, value=0.0, step=1.0)
        f_fat = n4.number_input("脂肪 (g)", min_value=0.0, max_value=300.0, value=0.0, step=1.0)

        submitted = st.form_submit_button("💾 儲存至飲食紀錄", type="primary", use_container_width=True)
        if submitted:
            clean_name = f_item.strip()
            if not clean_name:
                st.error("請輸入餐點品項名稱，不可留白。")
            else:
                final_kcal = f_kcal
                if final_kcal == 0 and (f_pro > 0 or f_carb > 0 or f_fat > 0):
                    final_kcal = round(f_pro * 4 + f_carb * 4 + f_fat * 9, 1)
                append_records_batch(
                    [[f_date.strftime("%Y-%m-%d"), f_meal, clean_name, final_kcal, f_pro, f_carb, f_fat]]
                )
                st.session_state.toast_msg = f"已儲存「{clean_name}」（{final_kcal:.0f} kcal）！"
                st.rerun()


# -------------------- Tab 3：趨勢圖表與營養分析 --------------------
with tab_chart:
    if df_all.empty:
        st.info("目前尚無資料可供分析。請先新增飲食紀錄，或從左側邊欄點擊「載入 7 天範例資料」。")
    else:
        dates_dt = pd.to_datetime(df_all["日期"])
        min_d, max_d = dates_dt.min().date(), dates_dt.max().date()

        d_col1, d_col2 = st.columns(2)
        start_d = d_col1.date_input("分析起始日期", value=min_d, min_value=min_d, max_value=max_d)
        end_d = d_col2.date_input("分析結束日期", value=max_d, min_value=min_d, max_value=max_d)

        if start_d > end_d:
            st.error("起始日期不可晚於結束日期。")
        else:
            mask = (df_all["日期"] >= start_d.strftime("%Y-%m-%d")) & (
                df_all["日期"] <= end_d.strftime("%Y-%m-%d")
            )
            df_filtered = df_all[mask]

            if df_filtered.empty:
                st.warning("選定日期區間內沒有飲食紀錄。")
            else:
                daily = (
                    df_filtered.groupby("日期", as_index=False)[
                        ["熱量(kcal)", "蛋白質(g)", "碳水(g)", "脂肪(g)"]
                    ]
                    .sum()
                    .sort_values("日期")
                )

                n_days = len(daily)
                avg_kcal = daily["熱量(kcal)"].mean()
                avg_pro = daily["蛋白質(g)"].mean()
                pro_hit_rate = (daily["蛋白質(g)"] >= pro_goal).mean() * 100
                kcal_ok_rate = (daily["熱量(kcal)"] <= kcal_goal).mean() * 100

                s1, s2, s3, s4 = st.columns(4)
                s1.metric("記錄天數", f"{n_days} 天")
                s2.metric("日均攝取熱量", f"{avg_kcal:,.0f} kcal", delta=f"對比目標 {avg_kcal - kcal_goal:+,.0f}", delta_color="inverse")
                s3.metric("日均蛋白質", f"{avg_pro:.1f} g", delta=f"對比目標 {avg_pro - pro_goal:+.1f} g")
                s4.metric("達標率（蛋白 / 熱量）", f"{pro_hit_rate:.0f}% / {kcal_ok_rate:.0f}%")

                chart_layout = dict(
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    margin=dict(l=20, r=20, t=52, b=20),
                    font=dict(family="Plus Jakarta Sans, Noto Sans TC, sans-serif"),
                )

                bar_colors = ["#EF4444" if v > kcal_goal else "#10B981" for v in daily["熱量(kcal)"]]
                fig_kcal = go.Figure(
                    data=[
                        go.Bar(
                            x=daily["日期"],
                            y=daily["熱量(kcal)"],
                            marker_color=bar_colors,
                            text=daily["熱量(kcal)"].round(0).astype(int),
                            textposition="outside",
                            name="攝取熱量",
                        )
                    ]
                )
                fig_kcal.add_hline(
                    y=kcal_goal,
                    line_dash="dash",
                    line_color="#EF4444",
                    line_width=2,
                    annotation_text=f"熱量目標 ({kcal_goal:,} kcal)",
                    annotation_position="top right",
                )
                fig_kcal.update_layout(
                    title="🔥 每日總熱量攝取趨勢（綠＝控管內｜紅＝超出目標）",
                    xaxis_type="category",
                    yaxis_title="熱量 (kcal)",
                    height=370,
                    **chart_layout,
                )
                st.plotly_chart(fig_kcal, use_container_width=True)

                fig_pro = go.Figure(
                    data=[
                        go.Scatter(
                            x=daily["日期"],
                            y=daily["蛋白質(g)"],
                            mode="lines+markers+text",
                            text=daily["蛋白質(g)"].round(1),
                            textposition="top center",
                            line=dict(color="#0D9488", width=3),
                            marker=dict(size=9, color="#0D9488"),
                            fill="tozeroy",
                            fillcolor="rgba(13, 148, 136, 0.14)",
                            name="蛋白質",
                        )
                    ]
                )
                fig_pro.add_hline(
                    y=pro_goal,
                    line_dash="dash",
                    line_color="#0F766E",
                    line_width=2,
                    annotation_text=f"蛋白質目標 ({pro_goal} g)",
                    annotation_position="top right",
                )
                fig_pro.update_layout(
                    title="🥩 每日蛋白質攝取趨勢",
                    xaxis_type="category",
                    yaxis_title="蛋白質 (g)",
                    height=350,
                    **chart_layout,
                )
                st.plotly_chart(fig_pro, use_container_width=True)

                g1, g2 = st.columns(2)
                with g1:
                    tot_p_kcal = df_filtered["蛋白質(g)"].sum() * 4
                    tot_c_kcal = df_filtered["碳水(g)"].sum() * 4
                    tot_f_kcal = df_filtered["脂肪(g)"].sum() * 9
                    if tot_p_kcal + tot_c_kcal + tot_f_kcal > 0:
                        fig_pie = go.Figure(
                            data=[
                                go.Pie(
                                    labels=["蛋白質 (4 kcal/g)", "碳水化合物 (4 kcal/g)", "脂肪 (9 kcal/g)"],
                                    values=[tot_p_kcal, tot_c_kcal, tot_f_kcal],
                                    hole=0.52,
                                    marker_colors=["#0D9488", "#F59E0B", "#F97316"],
                                    textinfo="percent+label",
                                )
                            ]
                        )
                        fig_pie.update_layout(title="🥗 三大營養素熱量佔比", height=360, showlegend=False, **chart_layout)
                        st.plotly_chart(fig_pie, use_container_width=True)
                    else:
                        st.info("目前紀錄尚未填寫三大營養素克數，無法繪製佔比圖。")

                with g2:
                    meal_sum = df_filtered.groupby("餐別", as_index=False)["熱量(kcal)"].sum()
                    fig_meal = px.bar(
                        meal_sum,
                        x="餐別",
                        y="熱量(kcal)",
                        title="🍽️ 各餐別累積熱量分布",
                        text_auto=".0f",
                        color="餐別",
                        color_discrete_sequence=["#10B981", "#0D9488", "#F59E0B", "#F97316"],
                    )
                    fig_meal.update_layout(showlegend=False, height=360, **chart_layout)
                    st.plotly_chart(fig_meal, use_container_width=True)


# -------------------- Tab 4：歷史明細管理 --------------------
with tab_history:
    if df_all.empty:
        st.info("目前尚無任何飲食紀錄。")
    else:
        fc1, fc2 = st.columns([1, 1.5])
        meal_filter = fc1.multiselect("依餐別篩選", MEAL_TYPES, default=MEAL_TYPES)
        keyword = fc2.text_input("搜尋品項關鍵字", placeholder="例如：雞胸、豆漿、壽司")

        df_view = df_all[df_all["餐別"].isin(meal_filter)].copy()
        if keyword.strip():
            df_view = df_view[df_view["品項"].str.contains(keyword.strip(), case=False, na=False)]

        st.dataframe(df_view.sort_values("日期", ascending=False), use_container_width=True)

        with st.expander("🗑️ 刪除錯誤紀錄"):
            options = {
                idx: f"#{idx} | {row['日期']} [{row['餐別']}] {row['品項']} ({row['熱量(kcal)']:.0f} kcal / {row['蛋白質(g)']:.1f}g)"
                for idx, row in df_all.iterrows()
            }
            del_ids = st.multiselect(
                "選擇要刪除的紀錄編號",
                options=list(options.keys()),
                format_func=lambda x: options[x],
            )
            if st.button("確認刪除選取項目", disabled=len(del_ids) == 0):
                st.session_state.records = df_all.drop(index=del_ids).reset_index(drop=True)
                st.session_state.toast_msg = f"已刪除 {len(del_ids)} 筆紀錄。"
                st.rerun()
