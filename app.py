# app.py —— Streamlit 界面
# 运行：streamlit run app.py
# 界面只负责显示和按钮，所有数据都通过 requests 去问 FastAPI（不直接连 MongoDB）

import os
from datetime import date
from pathlib import Path

import requests
import streamlit as st

API = os.getenv("API_URL", "http://localhost:8000").rstrip("/")

st.set_page_config(page_title="CafeLog", page_icon="☕", layout="wide")

# 风格卡片的颜色和小图标
STYLE_LOOK = {   # 马卡龙色只用在小地方，饱和度调低
    "키치·포토스팟": ("🎀", "#FBEAEF"), "파스텔·동화풍": ("🧁", "#F0EDFA"),
    "빈티지·레트로": ("📻", "#F5EFE6"), "클래식·유럽풍": ("🥐", "#F4F2EC"),
    "아늑한·우드톤": ("🪵", "#F1EBE3"), "캐릭터·테마": ("🧸", "#FBF5E4"),
    "통창·뷰": ("🌿", "#E9F3EC"), "동양풍": ("🍵", "#ECF1E8"),
}

# 整体样式：Pretendard 字体、圆角卡片、浅阴影（只改外观，不影响功能）
CSS = """
<style>
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');
html, body, [class*="st-"], button, input, textarea { font-family: 'Pretendard', sans-serif !important; }
[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 16px; border-color: #ECEEF2 !important;
  box-shadow: 0 2px 10px rgba(20, 30, 60, .04); }
.stButton > button, .stLinkButton > a { border-radius: 10px; }
.tag { display:inline-block; padding:2px 10px; margin:2px 4px 2px 0; border-radius:999px;
  font-size:13px; background:#F5F6F8; color:#4A4F5C; }
.sub { color:#7A7F8C; font-size:14px; }
.card-title { font-size:20px; font-weight:700; margin:4px 0 2px; white-space:nowrap;
  overflow:hidden; text-overflow:ellipsis; }
[class*="st-key-heart_on_"] button { background:#FF4D6D; border-color:#FF4D6D; color:#fff;
  animation: pop .35s ease; }
[class*="st-key-heart_on_"] button:hover { background:#F03A5C; border-color:#F03A5C; color:#fff; }
@keyframes pop { 0% { transform:scale(.9); } 60% { transform:scale(1.08); } 100% { transform:scale(1); } }
.strip { display:flex; overflow-x:auto; scroll-snap-type:x mandatory; border-radius:14px; margin-bottom:8px; }
.strip::-webkit-scrollbar { height:4px; }
.strip::-webkit-scrollbar-thumb { background:#C9CEDB; border-radius:4px; }
.strip figure { position:relative; flex:0 0 100%; margin:0; scroll-snap-align:start; }
.strip img { width:100%; aspect-ratio:1/1; object-fit:cover; display:block; }
.strip figcaption { position:absolute; right:8px; bottom:8px; padding:2px 8px; border-radius:999px;
  background:rgba(0,0,0,.45); color:#fff; font-size:12px; }
[data-testid="stIconMaterial"] { font-family: 'Material Symbols Rounded' !important; }
.one-line { white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
</style>
"""
STATUS_KO = {"want": "가고 싶은", "visited": "방문한"}


# ---------- 调用 API 的小工具（服务器没开时给提示，不让程序崩）----------
def call(method, path, **kw):
    try:
        r = requests.request(method, API + path, timeout=5, **kw)
    except requests.exceptions.RequestException:
        st.error("서버에 연결할 수 없어요. FastAPI 실행 상태와 API_URL을 확인해 주세요.")
        st.stop()
    try:
        data = r.json()
    except ValueError:
        st.error(f"서버 응답을 읽을 수 없어요 (HTTP {r.status_code}). FastAPI 터미널을 확인해 주세요.")
        st.stop()
    if r.status_code >= 400:
        return None, data.get("detail", "오류가 발생했어요") if isinstance(data, dict) else "오류가 발생했어요"
    return data, None


# 照片放在 static/images（Streamlit 静态文件），网页里可以直接用 app/static/... 显示
STATIC_DIR = Path(__file__).parent / "static" / "images"
IMG_DIR = STATIC_DIR if STATIC_DIR.exists() else Path(__file__).parent / "images"
CAN_SWIPE = STATIC_DIR.exists() and st.get_option("server.enableStaticServing")
PHOTO_LABEL = {"": "디저트", "_1": "매장 내부", "_2": "외관"}


def photo_box(cafe, height=160):
    """没有照片时显示风格色块"""
    icon, color = STYLE_LOOK[cafe["styles"][0]]
    st.markdown(
        f"<div style='height:{height}px;border-radius:14px;background:{color};"
        f"display:flex;align-items:center;justify-content:center;font-size:48px'>{icon}</div>",
        unsafe_allow_html=True)


def tags(items):
    return " ".join(f"<span class='tag'>#{t}</span>" for t in items)


def route_link(cafe):
    """카카오맵 매장 페이지 링크 (없으면 검색 링크)"""
    return cafe.get("map_url") or f"https://map.kakao.com/link/search/{cafe['name']} {cafe['area']}"


def cafe_photos(cafe):
    """NN.jpg, NN_1.jpg, NN_2.jpg 중 있는 것만 순서대로 (파일 이름, 라벨)"""
    out = []
    for suf in ["", "_1", "_2"]:
        name = f"{cafe['cafe_id']:02d}{suf}.jpg"
        if (IMG_DIR / name).exists():
            out.append((name, PHOTO_LABEL[suf]))
    return out


def photo_strip(cafe, height=160):
    """사진을 가로로 나란히 놓고, 옆으로 밀어서(스와이프/스크롤) 넘겨 보는 영역 (HTML + CSS)"""
    photos = cafe_photos(cafe)
    if not photos:
        photo_box(cafe, height)
        return
    if not CAN_SWIPE:                      # 静态文件没开时，先只显示第一张
        st.image(str(IMG_DIR / photos[0][0]), use_container_width=True)
        return
    items = "".join(
        f"<figure><img src='app/static/images/{name}'><figcaption>{label} {i + 1}/{len(photos)}</figcaption></figure>"
        for i, (name, label) in enumerate(photos))
    st.markdown(f"<div class='strip'>{items}</div>", unsafe_allow_html=True)


@st.fragment
def heart_button(c):
    """爱心按钮：点一下保存（变红），再点一下取消。只刷新这个按钮"""
    saved = st.session_state.setdefault("saved_now", {})   # cafe_id -> my_cafes 的 _id
    cid = c["cafe_id"]
    if cid in saved:
        if st.button("❤️ 저장됨", key=f"heart_on_{cid}", use_container_width=True):
            call("DELETE", f"/my-cafes/{saved.pop(cid)}")
            st.toast(f"{c['name']} 저장을 취소했어요")
            st.rerun(scope="fragment")
    elif st.button("🤍 가고 싶어요", key=f"heart_off_{cid}", use_container_width=True):
        res, err = call("POST", "/my-cafes", json={"cafe_id": cid})
        if err:
            st.toast(err)
        else:
            saved[cid] = res["id"]
            st.toast(f"{c['name']}을(를) 저장했어요")
        st.rerun(scope="fragment")


# ---------- 详情弹窗 ----------
@st.dialog("카페 정보", width="large")
def show_detail(c, saved):
    pic, info = st.columns([1, 1], gap="large")
    with pic:
        photo_strip(c)
    with info:
        head, heart = st.columns([4, 1])
        head.markdown(f"## {c['name']}")
        head.markdown(f"<span class='sub'>📍 {c['area']} · {c['address'] or '주소 정보 없음'}</span>",
                      unsafe_allow_html=True)
        if saved:
            heart.button("❤️ 저장됨", disabled=True, key="dlg_saved")
        elif heart.button("♡ 저장", key="dlg_add"):
            _, err = call("POST", "/my-cafes", json={"cafe_id": c["cafe_id"]})
            st.toast(err or f"{c['name']}을(를) 저장했어요")
            st.rerun()
        st.markdown(tags(c["styles"] + c["purposes"]), unsafe_allow_html=True)
        t2, t3 = st.tabs(["메뉴", "특징"])
        with t2:
            st.write(f"**대표 메뉴** {c['menu'] or '정보 없음'}")
            st.write(f"**가격** {c['price_note'] or '정보 없음'}")
        with t3:
            st.write(f"**분위기** {c['mood'] or '-'}")
            st.write(f"**시설·영업** {c['features'] or '-'}")
        st.link_button("카카오맵에서 보기", route_link(c), type="primary", use_container_width=True)


st.markdown(CSS, unsafe_allow_html=True)

# ---------- 读基础信息 ----------
meta, err = call("GET", "/meta")
if err:
    st.error(err)
    st.stop()
mine, err = call("GET", "/my-cafes")
if err:
    st.error(err)
    st.stop()
saved_ids = {m["cafe_id"] for m in mine}
st.session_state.saved_now = {m["cafe_id"]: m["_id"] for m in mine}   # 每次整页刷新时和服务器同步

if "style" not in st.session_state:
    st.session_state.style = None

# ---------- 侧边栏：搜索条件 ----------
with st.sidebar:
    st.title("☕ CafeLog")
    st.caption("취향대로 찾고, 나만의 카페로 기록해요")
    areas = st.multiselect("지역", meta["areas"])
    purposes = st.multiselect("방문 목적", meta["purposes"])
    budget = st.slider("디저트 예산 (원)", 3000, 20000, 20000, step=1000)
    st.caption("가격 정보가 없는 카페도 함께 보여줘요")

tab_find, tab_mine, tab_stats = st.tabs(["카페 탐색", "나의 카페", "통계"])

# ================= 탭 1：카페 탐색 =================
with tab_find:
    st.subheader("어떤 분위기가 끌리세요?")
    cols = st.columns(4)
    for i, s in enumerate(meta["styles"]):
        icon, _c = STYLE_LOOK[s]
        picked = st.session_state.style == s
        label = f"{icon} {s}  ·  {meta['style_counts'][s]}곳"
        if cols[i % 4].button(label, key=f"style_{s}", use_container_width=True,
                              type="primary" if picked else "secondary"):
            st.session_state.style = None if picked else s   # 再点一次取消
            st.rerun()

    params = {"area": areas, "purpose": purposes, "budget": budget}
    if st.session_state.style:
        params["style"] = [st.session_state.style]
    cafes, _ = call("GET", "/cafes", params=params)

    st.markdown(f"**{len(cafes)}곳**을 찾았어요")
    if not cafes:
        st.info("조건에 맞는 카페가 없어요. 지역이나 예산 조건을 조금 넓혀 보세요.")

    # 一行 3 张卡片，每行重新分栏，卡片上下对齐
    for row in range(0, len(cafes), 3):
        grid = st.columns(3)
        for col, c in zip(grid, cafes[row:row + 3]):
            with col.container(border=True):
                photo_strip(c)
                st.markdown(f"<div class='card-title'>{c['name']}</div>", unsafe_allow_html=True)
                st.markdown(f"<span class='sub'>📍 {c['area']} · {' · '.join(c['styles'])}</span>",
                            unsafe_allow_html=True)
                st.markdown(f"<div class='sub one-line'>🍰 {c['menu'] or '메뉴 정보 준비 중'}</div>",
                            unsafe_allow_html=True)
                st.markdown(tags(c["purposes"]), unsafe_allow_html=True)
                b1, b2 = st.columns(2)
                if b1.button("자세히 보기", key=f"more_{c['cafe_id']}", use_container_width=True):
                    show_detail(c, c["cafe_id"] in saved_ids)
                with b2:
                    heart_button(c)

# ================= 탭 2：나의 카페 =================
with tab_mine:
    stats, _ = call("GET", "/stats")
    m1, m2 = st.columns(2)
    m1.metric("가고 싶은 카페", f"{stats['want']}곳")
    m2.metric("방문한 카페", f"{stats['visited']}곳")

    # 筛选和排序
    f1, f2, f3, f4 = st.columns([1.2, 1, 1, 1.2])
    status = f1.radio("상태", ["전체", "가고 싶은", "방문한"], horizontal=True)
    area = f2.selectbox("지역 ", ["전체"] + meta["areas"])
    style = f3.selectbox("분위기", ["전체"] + meta["styles"])
    sort = f4.selectbox("정렬", ["최근 저장순", "최근 방문순", "이름순"])
    q = st.text_input("메모·카페 이름 검색", placeholder="예: 딸기")

    params = {"sort": {"최근 저장순": "saved", "최근 방문순": "visited", "이름순": "name"}[sort]}
    if status != "전체":
        params["status"] = {"가고 싶은": "want", "방문한": "visited"}[status]
    if area != "전체":
        params["area"] = area
    if style != "전체":
        params["style"] = style
    if q:
        params["q"] = q
    items, _ = call("GET", "/my-cafes", params=params)

    if not items:
        st.info("아직 기록이 없어요. '카페 탐색'에서 마음에 드는 카페를 저장해 보세요.")

    for m in items:
        c = m["cafe"]
        with st.container(border=True):
            left, right = st.columns([1, 3])
            with left:
                photo_strip(c, height=110)
            with right:
                badge = "♡ 가고 싶은" if m["status"] == "want" else "✓ 방문한"
                st.markdown(f"**{c['name']}**  ·  {c['area']}  ·  {badge}")
                if m["status"] == "want":
                    b1, b2 = st.columns(2)
                    if b1.button(f"{c['name']} 방문 완료", key=f"visit_{m['_id']}", type="primary"):
                        call("PUT", f"/my-cafes/{m['_id']}", json={"status": "visited"})
                        st.rerun()
                else:
                    d = st.date_input("방문 날짜", value=date.fromisoformat(m["visit_date"]),
                                      key=f"date_{m['_id']}")
                    memo = st.text_area("메모", value=m.get("memo", ""), key=f"memo_{m['_id']}",
                                        placeholder="어떤 디저트를 먹었는지, 분위기는 어땠는지")
                    b1, b2 = st.columns(2)
                    if b1.button("저장", key=f"save_{m['_id']}", type="primary"):
                        call("PUT", f"/my-cafes/{m['_id']}",
                             json={"visit_date": d.isoformat(), "memo": memo})
                        st.toast("저장했어요")
                        st.rerun()
                if b2.button("목록에서 삭제", key=f"del_{m['_id']}"):
                    call("DELETE", f"/my-cafes/{m['_id']}")
                    st.rerun()

# ================= 탭 3：통계 =================
with tab_stats:
    stats, _ = call("GET", "/stats")
    if stats["visited"] == 0:
        st.info("방문한 카페가 생기면 나의 카페 취향을 보여드려요.")
    else:
        st.subheader("내가 방문한 카페 분위기")
        st.bar_chart(stats["by_style"])
        st.subheader("지역별 방문 수")
        st.bar_chart(stats["by_area"])
