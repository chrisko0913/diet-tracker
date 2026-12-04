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
    page_title="AI 飲食熱量與蛋白質紀錄器",
    page_icon="🥗",
    layout="wide",
)

# --- 常數定義 ---
COLUMNS = ["日期", "餐別", "品項", "熱量(kcal)", "蛋白質(g)", "碳水(g)", "脂肪(g)"]
MEAL_TYPES = ["早餐", "午餐", "晚餐", "點心/飲品"]
GEMINI_MODELS = ["gemini-2.5-flash", "gemini-flash-latest", "gemini-2.0-flash"]

# 台灣常見外食資料庫：(分類, 品項名稱, 基準熱量, 蛋白質, 碳水, 脂肪, 客製類型)
# 客製類型："rice"=可調飯量(基準為正常飯), "drink"=可調甜度(基準為無糖), "none"=一般餐點
FOOD_DB = [
    # 健康餐盒
    ("健康餐盒", "舒肥雞胸健康餐盒", 620, 44, 72, 16, "rice"),
    ("健康餐盒", "嫩煎雞腿排健康餐盒", 720, 40, 72, 26, "rice"),
    ("健康餐盒", "烤鮭魚健康餐盒", 690, 38, 70, 26, "rice"),
    ("健康餐盒", "薄鹽烤鯖魚健康餐盒", 680, 35, 70, 27, "rice"),
    ("健康餐盒", "板腱牛排健康餐盒", 660, 42, 70, 20, "rice"),
    ("健康餐盒", "蒜泥白肉健康餐盒", 700, 34, 72, 28, "rice"),
    ("健康餐盒", "胡麻豆腐素食餐盒", 540, 22, 74, 16, "rice"),
    # 便利商店
    ("便利商店", "即食舒肥雞胸肉 (1包)", 135, 25, 2, 3, "none"),
    ("便利商店", "茶葉蛋 (1顆)", 75, 7, 1, 5, "none"),
    ("便利商店", "溫泉蛋 / 溏心蛋 (1顆)", 80, 6.5, 1.5, 5, "none"),
    ("便利商店", "烤地瓜 (中型約150g)", 185, 2.5, 42, 0.5, "none"),
    ("便利商店", "鮭魚 / 鮪魚御飯糰", 210, 5.5, 36, 4.5, "none"),
    ("便利商店", "雞胸肉沙拉盒（和風醬）", 210, 22, 14, 7, "none"),
    ("便利商店", "超商烤雞腿便當", 760, 32, 95, 26, "rice"),
    ("便利商店", "超商義式嫩雞花椰菜飯", 460, 30, 55, 12, "rice"),
    ("便利商店", "無糖高纖豆漿 (400ml)", 160, 14, 10, 6, "none"),
    ("便利商店", "高蛋白牛奶 / 豆漿 (1瓶)", 220, 20, 18, 7, "none"),
    ("便利商店", "希臘式無糖優格 (1杯)", 120, 10, 9, 4.5, "none"),
    # 早餐店
    ("早餐店", "原味蛋餅", 270, 9, 32, 12, "none"),
    ("早餐店", "鮪魚蛋餅", 360, 16, 33, 18, "none"),
    ("早餐店", "起司蛋餅", 340, 13, 33, 17, "none"),
    ("早餐店", "里肌豬排蛋吐司", 420, 24, 38, 19, "none"),
    ("早餐店", "燻雞蛋吐司", 370, 21, 38, 14, "none"),
    ("早餐店", "卡啦雞腿堡（加蛋）", 620, 26, 48, 35, "none"),
    ("早餐店", "鐵板麵加蛋（黑胡椒/蘑菇）", 580, 18, 75, 22, "none"),
    ("早餐店", "蘿蔔糕 (2片) 加蛋", 330, 10, 40, 14, "none"),
    ("早餐店", "傳統飯糰（全配）", 520, 14, 68, 21, "none"),
    # 速食與炸物
    ("速食/炸物", "大麥克漢堡", 550, 26, 45, 29, "none"),
    ("速食/炸物", "雙層牛肉吉事堡", 450, 26, 34, 23, "none"),
    ("速食/炸物", "麥香雞漢堡", 380, 15, 39, 18, "none"),
    ("速食/炸物", "勁辣雞腿堡", 510, 22, 46, 26, "none"),
    ("速食/炸物", "嫩煎雞腿堡", 360, 25, 36, 13, "none"),
    ("速食/炸物", "麥克雞塊 (6塊)", 270, 16, 16, 16, "none"),
    ("速食/炸物", "中份薯條", 330, 4, 42, 16, "none"),
    ("速食/炸物", "炸雞腿 / 雞排 (1份)", 480, 32, 22, 29, "none"),
    # 日式與迴轉壽司
    ("日式/壽司", "鮭魚握壽司 (2貫)", 150, 8, 22, 3.5, "none"),
    ("日式/壽司", "炙燒鮭魚肚握壽司 (2貫)", 190, 8, 22, 8, "none"),
    ("日式/壽司", "鮪魚握壽司 (2貫)", 110, 8, 20, 0.5, "none"),
    ("日式/壽司", "鮮蝦握壽司 (2貫)", 100, 6, 19, 0.5, "none"),
    ("日式/壽司", "茶碗蒸 (1碗)", 95, 8, 6, 4, "none"),
    ("日式/壽司", "日式牛肉丼飯（中碗）", 720, 26, 98, 24, "rice"),
    ("日式/壽司", "豚骨拉麵 (1碗)", 680, 26, 76, 28, "none"),
    # 小吃與便當
    ("小吃/自助餐", "雞肉飯（小碗）", 380, 15, 55, 11, "rice"),
    ("小吃/自助餐", "滷肉飯（小碗）", 450, 12, 56, 19, "rice"),
    ("小吃/自助餐", "台式排骨便當", 880, 34, 105, 35, "rice"),
    ("小吃/自助餐", "滷雞腿便當", 790, 36, 98, 26, "rice"),
    ("小吃/自助餐", "水餃 (10顆，高麗菜/韭菜豬肉)", 520, 20, 58, 22, "none"),
    ("小吃/自助餐", "鍋貼 (10顆)", 680, 22, 68, 34, "none"),
    ("小吃/自助餐", "紅燒牛肉麵 (1碗)", 660, 32, 78, 23, "none"),
    ("小吃/自助餐", "鹽水雞餐（雞胸+3樣青菜）", 360, 38, 18, 14, "none"),
    ("小吃/自助餐", "燙青菜 (1份，少油)", 85, 3, 9, 4, "none"),
    # 飲品與健身補給
    ("飲品/補給", "乳清蛋白 (1匙，泡水)", 120, 24, 3, 1.5, "none"),
    ("飲品/補給", "蛋白棒 (1支)", 210, 20, 21, 7, "none"),
    ("飲品/補給", "無糖綠茶 / 烏龍茶 / Zero 可樂", 0, 0, 0, 0, "none"),
    ("飲品/補給", "純茶類手搖飲 (大杯)", 0, 0, 0, 0, "drink"),
    ("飲品/補給", "鮮奶茶 / 拿鐵紅茶 (大杯)", 140, 6, 12, 7, "drink"),
    ("飲品/補給", "珍珠鮮奶茶 (大杯)", 320, 7, 56, 8, "drink"),
    ("飲品/補給", "美式咖啡 (大杯)", 15, 0.5, 2, 0, "drink"),
    ("飲品/補給", "拿鐵咖啡 (大杯)", 180, 9, 14, 9, "drink"),
]

# 飯量調整：(顯示文字, 熱量差, 蛋白質差, 碳水差, 脂肪差)
RICE_OPTIONS = {
    "正常飯": (0, 0, 0, 0),
    "少飯 (75%)": (-70, -1.5, -16, 0),
    "半飯 (50%)": (-140, -3, -32, 0),
    "去飯換菜": (-240, 2, -55, 0),
}

# 甜度調整（以無糖為基準加上額外糖分熱量）
SUGAR_OPTIONS = {
    "無糖 (0%)": (0, 0),
    "微糖 (30%)": (60, 15),
    "半糖 (50%)": (100, 25),
    "少糖 (70%)": (140, 35),
    "全糖 (100%)": (180, 45),
}


# --- 模組一：狀態初始化與資料處理 ---
def init_state():
    if "records" not in st.session_state:
        st.session_state.records = pd.DataFrame(columns=COLUMNS)
    if "kcal_goal" not in st.session_state:
        st.session_state.kcal_goal = 2000
    if "protein_goal" not in st.session_state:
        st.session_state.protein_goal = 130
    if "carb_goal" not in st.session_state:
        st.session_state.carb_goal = 200
    if "fat_goal" not in st.session_state:
        st.session_state.fat_goal = 65
    if "ai_draft" not in st.session_state:
        st.session_state.ai_draft = None
    if "ai_summary" not in st.session_state:
        st.session_state.ai_summary = ""
    if "user_api_key" not in st.session_state:
        st.session_state.user_api_key = ""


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


def generate_sample_data():
    """產生近 7 天的示範飲食紀錄，方便展示與驗收"""
    today = datetime.date.today()
    sample_templates = [
        ("早餐", "無糖高纖豆漿 (400ml)", 160, 14, 10, 6),
        ("早餐", "茶葉蛋 (2顆)", 150, 14, 2, 10),
        ("午餐", "舒肥雞胸健康餐盒（半飯）", 480, 41, 40, 16),
        ("點心/飲品", "乳清蛋白 (1匙，泡水)", 120, 24, 3, 1.5),
        ("晚餐", "薄鹽烤鯖魚健康餐盒（少飯）", 610, 33.5, 54, 27),
    ]
    rows = []
    offsets = [-80, 140, -50, 220, -100, 90, -20]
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


# --- 模組二：營養目標與 AI 辨識核心 ---
def calculate_tdee(gender, weight_kg, height_cm, age, activity_factor):
    base = 10 * weight_kg + 6.25 * height_cm - 5 * age
    bmr = base + 5 if gender == "男性" else base - 161
    return round(bmr), round(bmr * activity_factor)


def analyze_food_with_gemini(api_key, text_desc, pil_image=None):
    """呼叫 Gemini 多模態模型，從食物照片或文字描述估算營養素並回傳結構化清單"""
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
        "規則：所有數值必須為非負數字；若使用者有寫「半飯、少飯、無糖、去皮」等客製條件，請務必反映在估算結果中。"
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
    # 移除可能殘留的 markdown 程式碼區塊標記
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

# --- 側邊欄：目標設定、AI 金鑰狀態與資料管理 ---
with st.sidebar:
    st.header("🎯 每日營養目標設定")
    st.session_state.kcal_goal = st.number_input(
        "每日熱量目標 (kcal)", min_value=500, max_value=6000, value=st.session_state.kcal_goal, step=50
    )
    st.session_state.protein_goal = st.number_input(
        "每日蛋白質目標 (g)", min_value=20, max_value=400, value=st.session_state.protein_goal, step=5
    )
    st.session_state.carb_goal = st.number_input(
        "每日碳水目標 (g)", min_value=20, max_value=800, value=st.session_state.carb_goal, step=10
    )
    st.session_state.fat_goal = st.number_input(
        "每日脂肪目標 (g)", min_value=10, max_value=250, value=st.session_state.fat_goal, step=5
    )

    with st.expander("🧮 不知道怎麼設？快速估算 TDEE"):
        g = st.radio("性別", ["男性", "女性"], horizontal=True)
        w = st.number_input("體重 (kg)", min_value=30.0, max_value=200.0, value=70.0, step=0.5)
        h = st.number_input("身高 (cm)", min_value=120.0, max_value=220.0, value=175.0, step=0.5)
        a = st.number_input("年齡", min_value=12, max_value=100, value=20, step=1)
        act_map = {
            "久坐少動 (1.2)": 1.2,
            "輕度活動：每週運動 1-3 天 (1.375)": 1.375,
            "中度活動：每週運動 3-5 天 (1.55)": 1.55,
            "高度活動：每週運動 6-7 天 (1.725)": 1.725,
        }
        act_label = st.selectbox("日常活動量", list(act_map.keys()), index=2)
        bmr, tdee = calculate_tdee(g, w, h, a, act_map[act_label])
        st.caption(f"估算 BMR：**{bmr} kcal** ｜ 估算 TDEE：**{tdee} kcal**")
        st.caption(f"減脂參考：**{max(1200, tdee - 300)} kcal** ｜ 建議蛋白質：**{round(w * 1.6)} ~ {round(w * 2.0)} g**")

    st.divider()
    st.header("🤖 AI 辨識設定")
    if key_source == "secrets":
        st.success("已透過雲端 Secrets 啟用 Gemini AI")
    else:
        st.session_state.user_api_key = st.text_input(
            "臨時輸入 Gemini API Key",
            value=st.session_state.user_api_key,
            type="password",
            help="建議部署後直接設定於 Streamlit Cloud 的 Secrets (GEMINI_API_KEY)，不需每次重填。",
        )
        if key_source == "sidebar":
            st.success("已填入臨時 API Key")
        else:
            st.caption("尚未設定 API Key（不影響「台灣外食庫」與圖表功能）")

    st.divider()
    st.header("💾 資料備份與範例")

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


# --- 主畫面頂部：今日營養總覽（全分頁共用） ---
st.title("🥗 AI 飲食熱量與蛋白質紀錄器")

top_l, top_r = st.columns([1, 3])
with top_l:
    view_date = st.date_input("📅 紀錄 / 檢視日期", value=datetime.date.today())
view_date_str = view_date.strftime("%Y-%m-%d")

df_all = st.session_state.records
df_day = df_all[df_all["日期"] == view_date_str] if not df_all.empty else pd.DataFrame(columns=COLUMNS)

day_kcal = df_day["熱量(kcal)"].sum()
day_pro = df_day["蛋白質(g)"].sum()
day_carb = df_day["碳水(g)"].sum()
day_fat = df_day["脂肪(g)"].sum()

kcal_rem = st.session_state.kcal_goal - day_kcal
pro_pct = (day_pro / st.session_state.protein_goal * 100) if st.session_state.protein_goal > 0 else 0

m1, m2, m3, m4 = st.columns(4)
m1.metric(
    "當日總熱量",
    f"{day_kcal:,.0f} kcal",
    delta=f"剩餘 {kcal_rem:,.0f} kcal" if kcal_rem >= 0 else f"超出 {abs(kcal_rem):,.0f} kcal",
    delta_color="normal" if kcal_rem >= 0 else "inverse",
)
m2.metric(
    "當日蛋白質",
    f"{day_pro:.1f} g",
    delta=f"達成 {pro_pct:.1f}% (目標 {st.session_state.protein_goal}g)",
)
m3.metric("當日碳水化合物", f"{day_carb:.1f} g", delta=f"目標 {st.session_state.carb_goal}g", delta_color="off")
m4.metric("當日脂肪", f"{day_fat:.1f} g", delta=f"目標 {st.session_state.fat_goal}g", delta_color="off")

p1, p2 = st.columns(2)
with p1:
    kcal_ratio = min(day_kcal / st.session_state.kcal_goal, 1.0) if st.session_state.kcal_goal > 0 else 0.0
    st.write(f"**熱量進度**：{day_kcal:.0f} / {st.session_state.kcal_goal} kcal")
    st.progress(kcal_ratio)
with p2:
    pro_ratio = min(day_pro / st.session_state.protein_goal, 1.0) if st.session_state.protein_goal > 0 else 0.0
    st.write(f"**蛋白質進度**：{day_pro:.1f} / {st.session_state.protein_goal} g")
    st.progress(pro_ratio)

if day_kcal > st.session_state.kcal_goal:
    st.warning(f"⚠️ {view_date_str} 熱量已超出每日目標 {abs(kcal_rem):.0f} kcal，下一餐可優先選擇高蛋白低脂食物。")
elif day_pro >= st.session_state.protein_goal and day_kcal > 0:
    st.success(f"🎉 太棒了！{view_date_str} 蛋白質已達標，且熱量維持在目標範圍內。")

st.divider()

# --- 主功能五大分頁 ---
tab_ai, tab_db, tab_manual, tab_chart, tab_history = st.tabs(
    ["🤖 AI 拍照 / 一句話紀錄", "🍱 台灣外食庫快選", "✍️ 手動自訂輸入", "📊 趨勢圖表與分析", "📋 歷史明細管理"]
)

# ==================== Tab 1：AI 拍照 / 一句話自動估算 ====================
with tab_ai:
    st.subheader("拍照或打一句話，讓 AI 自動幫你算熱量與蛋白質")

    ai_col1, ai_col2 = st.columns([1.2, 1], gap="large")
    with ai_col1:
        ai_meal = st.selectbox("選擇餐別", MEAL_TYPES, key="ai_meal")
        ai_text = st.text_area(
            "描述你吃了什麼（可單獨打字，或搭配照片補充半飯／無糖等細節）",
            placeholder="例如：雞胸肉健康餐盒半飯、一顆茶葉蛋、大杯無糖鮮奶茶",
            height=100,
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
                st.error("尚未設定 Gemini API Key！請於左側邊欄填入，或在 Streamlit Cloud 後台 Secrets 設定 GEMINI_API_KEY。")
            elif not ai_text.strip() and pil_img is None:
                st.error("請至少輸入「文字描述」或上傳「食物照片」其中一項。")
            else:
                with st.spinner("Gemini AI 正在分析食物份量與營養素..."):
                    try:
                        df_est, summary, used_model = analyze_food_with_gemini(api_key, ai_text, pil_img)
                        st.session_state.ai_draft = df_est
                        st.session_state.ai_summary = f"{summary}（模型：{used_model}）" if summary else f"分析完成（模型：{used_model}）"
                    except Exception as e:
                        st.error(f"AI 分析失敗：{e}")

    with ai_col2:
        st.markdown("#### 🔍 估算結果確認區")
        if st.session_state.ai_draft is None:
            st.info(
                "在左側輸入文字或上傳照片並按下「開始 AI 營養估算」，結果會出現在這裡。\n\n"
                "寫入紀錄前，你可以像操作 Excel 一樣直接點擊表格微調任何數字。"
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
            st.caption(f"本次預計加入：共 **{len(edited_draft)}** 項 ｜ 總熱量 **{est_k:.0f} kcal** ｜ 總蛋白質 **{est_p:.1f} g**")

            b_save, b_clear = st.columns(2)
            if b_save.button("✅ 確認並全部加入紀錄", type="primary", use_container_width=True):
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
                    st.session_state.toast_msg = f"已將 {len(rows_to_add)} 筆 AI 估算餐點加入 {view_date_str}！"
                    st.rerun()

            if b_clear.button("✖️ 取消重來", use_container_width=True):
                st.session_state.ai_draft = None
                st.session_state.ai_summary = ""
                st.rerun()


# ==================== Tab 2：台灣常見外食庫快選 ====================
with tab_db:
    st.subheader("免打字、不用查表：搜尋台灣常見外食並自動換算客製選項")

    categories = ["全部"] + sorted(list({item[0] for item in FOOD_DB}))
    db_c1, db_c2, db_c3 = st.columns([1, 1.3, 1])
    sel_cat = db_c1.selectbox("分類篩選", categories)
    db_search = db_c2.text_input("關鍵字搜尋", placeholder="例如：雞胸、蛋餅、鮭魚、鮮奶茶")
    db_meal = db_c3.selectbox("加入至哪個餐別", MEAL_TYPES, key="db_meal")

    filtered_db = [
        item for item in FOOD_DB
        if (sel_cat == "全部" or item[0] == sel_cat)
        and (not db_search.strip() or db_search.strip().lower() in item[1].lower() or db_search.strip().lower() in item[0].lower())
    ]

    if not filtered_db:
        st.warning("找不到符合的品項，請換個關鍵字，或切換至「🤖 AI 拍照 / 一句話紀錄」直接幫你算！")
    else:
        item_labels = [f"[{it[0]}] {it[1]}" for it in filtered_db]
        sel_idx = st.selectbox("選擇餐點品項", range(len(filtered_db)), format_func=lambda i: item_labels[i])
        cat, name, b_k, b_p, b_c, b_f, adj_type = filtered_db[sel_idx]

        opt_col1, opt_col2 = st.columns([1.2, 1])
        suffix = ""
        adj_k, adj_p, adj_c, adj_f = 0.0, 0.0, 0.0, 0.0

        with opt_col1:
            if adj_type == "rice":
                rice_choice = st.radio("飯量客製", list(RICE_OPTIONS.keys()), horizontal=True)
                adj_k, adj_p, adj_c, adj_f = RICE_OPTIONS[rice_choice]
                if rice_choice != "正常飯":
                    suffix = f"（{rice_choice}）"
            elif adj_type == "drink":
                sugar_choice = st.radio("甜度客製", list(SUGAR_OPTIONS.keys()), horizontal=True)
                adj_k, adj_c = SUGAR_OPTIONS[sugar_choice]
                suffix = f"（{sugar_choice}）"
            else:
                st.caption("此品項為標準份量，可直接調整右側份數倍率。")

        with opt_col2:
            qty = st.number_input("份數倍率", min_value=0.5, max_value=10.0, value=1.0, step=0.5, key="db_qty")

        final_k = max(0.0, round((b_k + adj_k) * qty, 1))
        final_p = max(0.0, round((b_p + adj_p) * qty, 1))
        final_c = max(0.0, round((b_c + adj_c) * qty, 1))
        final_f = max(0.0, round((b_f + adj_f) * qty, 1))

        qty_tag = "" if qty == 1.0 else f" x{qty:g}"
        final_label = f"{name}{suffix}{qty_tag}"

        st.info(
            f"即將加入：**{final_label}** ｜ "
            f"熱量 **{final_k:.0f} kcal** ｜ 蛋白質 **{final_p:.1f} g** ｜ 碳水 **{final_c:.1f} g** ｜ 脂肪 **{final_f:.1f} g**"
        )

        if st.button("➕ 一鍵加入至當日紀錄", type="primary", use_container_width=True):
            append_records_batch([[view_date_str, db_meal, final_label, final_k, final_p, final_c, final_f]])
            st.session_state.toast_msg = f"已加入「{final_label}」至 {view_date_str}！"
            st.rerun()

    st.subheader(f"📌 {view_date_str} 已紀錄明細")
    if df_day.empty:
        st.caption("這一天還沒有任何紀錄。")
    else:
        st.dataframe(df_day.reset_index(drop=True), use_container_width=True)


# ==================== Tab 3：手動自訂輸入 ====================
with tab_manual:
    st.subheader("手動輸入精準營養標示（適用包裝食品或自煮秤重）")
    with st.form("custom_meal_form", clear_on_submit=True):
        f_c1, f_c2 = st.columns(2)
        f_date = f_c1.date_input("日期", value=view_date)
        f_meal = f_c2.selectbox("餐別", MEAL_TYPES)
        f_item = st.text_input("餐點品項名稱", placeholder="例如：自煮嫩煎雞腿排 180g＋燙花椰菜")

        n1, n2, n3, n4 = st.columns(4)
        f_kcal = n1.number_input("熱量 (kcal，填 0 自動依營養素換算)", min_value=0.0, max_value=5000.0, value=0.0, step=10.0)
        f_pro = n2.number_input("蛋白質 (g)", min_value=0.0, max_value=300.0, value=0.0, step=1.0)
        f_carb = n3.number_input("碳水 (g)", min_value=0.0, max_value=500.0, value=0.0, step=1.0)
        f_fat = n4.number_input("脂肪 (g)", min_value=0.0, max_value=300.0, value=0.0, step=1.0)

        submitted = st.form_submit_button("💾 儲存自訂餐點", use_container_width=True)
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


# ==================== Tab 4：趨勢圖表與營養分析 ====================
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
                pro_hit_rate = (daily["蛋白質(g)"] >= st.session_state.protein_goal).mean() * 100
                kcal_ok_rate = (daily["熱量(kcal)"] <= st.session_state.kcal_goal).mean() * 100

                s1, s2, s3, s4 = st.columns(4)
                s1.metric("記錄天數", f"{n_days} 天")
                s2.metric("日均攝取熱量", f"{avg_kcal:,.0f} kcal")
                s3.metric("日均蛋白質", f"{avg_pro:.1f} g")
                s4.metric("蛋白質達標率 / 熱量控管率", f"{pro_hit_rate:.0f}% / {kcal_ok_rate:.0f}%")

                fig_kcal = px.bar(
                    daily,
                    x="日期",
                    y="熱量(kcal)",
                    title="每日總熱量攝取趨勢",
                    text_auto=".0f",
                    color_discrete_sequence=["#2E86AB"],
                )
                fig_kcal.add_hline(
                    y=st.session_state.kcal_goal,
                    line_dash="dash",
                    line_color="#E63946",
                    annotation_text=f"熱量上限 ({st.session_state.kcal_goal} kcal)",
                    annotation_position="top right",
                )
                fig_kcal.update_layout(xaxis_type="category", height=360)
                st.plotly_chart(fig_kcal, use_container_width=True)

                fig_pro = px.line(
                    daily,
                    x="日期",
                    y="蛋白質(g)",
                    markers=True,
                    title="每日蛋白質攝取趨勢",
                    text=daily["蛋白質(g)"].round(1),
                    color_discrete_sequence=["#2A9D8F"],
                )
                fig_pro.update_traces(textposition="top center")
                fig_pro.add_hline(
                    y=st.session_state.protein_goal,
                    line_dash="dash",
                    line_color="#264653",
                    annotation_text=f"蛋白質目標 ({st.session_state.protein_goal} g)",
                    annotation_position="top right",
                )
                fig_pro.update_layout(xaxis_type="category", height=360)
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
                                    hole=0.45,
                                    marker_colors=["#2A9D8F", "#E9C46A", "#F4A261"],
                                )
                            ]
                        )
                        fig_pie.update_layout(title="三大營養素熱量佔比", height=360)
                        st.plotly_chart(fig_pie, use_container_width=True)
                    else:
                        st.info("目前紀錄尚未填寫三大營養素克數，無法繪製佔比圓餅圖。")

                with g2:
                    meal_sum = df_filtered.groupby("餐別", as_index=False)["熱量(kcal)"].sum()
                    fig_meal = px.bar(
                        meal_sum,
                        x="餐別",
                        y="熱量(kcal)",
                        title="各餐別累積熱量分布",
                        text_auto=".0f",
                        color="餐別",
                        color_discrete_sequence=px.colors.qualitative.Set2,
                    )
                    fig_meal.update_layout(showlegend=False, height=360)
                    st.plotly_chart(fig_meal, use_container_width=True)


# ==================== Tab 5：歷史明細管理 ====================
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
