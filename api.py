# api.py —— FastAPI 服务器（Streamlit 和 MongoDB 中间的那一层）
# 运行：uvicorn api:app --reload --port 8000
#
# 两个集合（collection）：
#   cafes     咖啡店信息（65 家，每次启动时和 cafes.json 同步）
#   my_cafes  我的咖啡店记录（想去 / 去过 + 日期 + 备注）

import json
from datetime import date, datetime
from pathlib import Path
from typing import List, Optional

from bson import ObjectId
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

from db import get_db

app = FastAPI(title="CafeLog API")
db = get_db()

STYLES = ["키치·포토스팟", "파스텔·동화풍", "빈티지·레트로", "클래식·유럽풍",
          "아늑한·우드톤", "캐릭터·테마", "통창·뷰", "동양풍"]
AREAS = ["연남동", "홍대", "연희동"]
PURPOSES = ["사진", "디저트", "조용", "작업", "대화"]


# 启动时按 cafes.json 补充新店、更新已有店的信息（不删除数据库里的其他数据）
@app.on_event("startup")
def seed():
    data = json.loads(Path(__file__).with_name("cafes.json").read_text(encoding="utf-8"))
    try:
        for cafe in data:
            db.cafes.update_one({"cafe_id": cafe["cafe_id"]}, {"$set": cafe}, upsert=True)
        print(f"[CafeLog] 카페 {len(data)}곳 동기화 완료", flush=True)
    except Exception as e:
        raise RuntimeError("카페 초기화 실패: " + type(e).__name__) from None


def clean(doc):
    """MongoDB 的 _id 不能直接转 JSON，换成字符串"""
    doc["_id"] = str(doc["_id"])
    return doc


# ---------- 基本信息 ----------
@app.get("/meta")
def meta():
    # 스타일별 카페 수 = SELECT style, COUNT(*) ... GROUP BY style
    found = {r["_id"]: r["n"] for r in db.cafes.aggregate([
        {"$unwind": "$styles"}, {"$group": {"_id": "$styles", "n": {"$sum": 1}}}])}
    counts = {s: found.get(s, 0) for s in STYLES}
    return {"styles": STYLES, "areas": AREAS, "purposes": PURPOSES, "style_counts": counts}


# ---------- 咖啡店搜索（GET）----------
@app.get("/cafes")
def search_cafes(
    area: List[str] = Query(default=[]),
    style: List[str] = Query(default=[]),
    purpose: List[str] = Query(default=[]),
    budget: Optional[int] = None,
):
    cond = {}
    if area:
        cond["area"] = {"$in": area}
    if style:
        cond["styles"] = {"$in": style}          # 选了任一风格就算符合
    if purpose:
        cond["purposes"] = {"$in": purpose}      # 选了任一目的就算符合
    if budget:
        # 价格不明的店也显示，只排除"明确超预算"的店
        cond["$or"] = [{"price": {"$lte": budget}}, {"price": None}]
    cafes = [clean(c) for c in db.cafes.find(cond)]
    # 风格和目的匹配得越多排越前面，再按名字排
    cafes.sort(key=lambda c: (-len(set(c.get("styles", [])) & set(style))
                              - len(set(c.get("purposes", [])) & set(purpose)), c["name"]))
    return cafes


@app.get("/cafes/{cafe_id}")
def get_cafe(cafe_id: int):
    cafe = db.cafes.find_one({"cafe_id": cafe_id})
    if not cafe:
        raise HTTPException(404, "카페를 찾을 수 없어요")
    return clean(cafe)


# ---------- 我的咖啡店（GET / POST / PUT / DELETE）----------
class NewMyCafe(BaseModel):
    cafe_id: int


class UpdateMyCafe(BaseModel):
    status: Optional[str] = None       # "want" 想去 / "visited" 去过
    visit_date: Optional[str] = None   # "2026-12-09"
    memo: Optional[str] = None


@app.get("/my-cafes")
def list_my_cafes(
    status: Optional[str] = None,
    area: Optional[str] = None,
    style: Optional[str] = None,
    q: Optional[str] = None,            # 备注 / 店名关键词
    sort: str = "saved",                # saved 最近保存 / visited 最近去过 / name 名字
):
    # aggregate 파이프라인 = SQL 의 SELECT ... FROM my_cafes JOIN cafes WHERE ... ORDER BY ...
    pipeline = [
        {"$match": {"status": status} if status else {}},                 # WHERE status = ?
        {"$lookup": {"from": "cafes", "localField": "cafe_id",            # JOIN cafes
                     "foreignField": "cafe_id", "as": "cafe"}},
        {"$unwind": "$cafe"},                                              # 1:1 로 펼치기
    ]
    cond = {}
    if area:
        cond["cafe.area"] = area                                           # AND cafe.area = ?
    if style:
        cond["cafe.styles"] = style                                        # AND ? IN cafe.styles
    if q:
        cond["$or"] = [{"memo": {"$regex": q}}, {"cafe.name": {"$regex": q}}]   # LIKE '%q%'
    if cond:
        pipeline.append({"$match": cond})
    order = {"visited": {"visit_date": -1}, "name": {"cafe.name": 1}}.get(sort, {"saved_at": -1})
    pipeline.append({"$sort": order})                                      # ORDER BY
    items = []
    for m in db.my_cafes.aggregate(pipeline):
        m["cafe"] = clean(m["cafe"])
        items.append(clean(m))
    return items


@app.post("/my-cafes")
def add_my_cafe(body: NewMyCafe):
    if not db.cafes.find_one({"cafe_id": body.cafe_id}):
        raise HTTPException(404, "카페를 찾을 수 없어요")
    # 同一家店不能重复收藏
    if db.my_cafes.find_one({"cafe_id": body.cafe_id}):
        raise HTTPException(409, "이미 저장한 카페예요")
    doc = {"cafe_id": body.cafe_id, "status": "want", "saved_at": datetime.now().isoformat(),
           "visit_date": None, "memo": ""}
    result = db.my_cafes.insert_one(doc)
    return {"ok": True, "id": str(result.inserted_id)}


@app.put("/my-cafes/{my_id}")
def update_my_cafe(my_id: str, body: UpdateMyCafe):
    changes = {k: v for k, v in body.dict().items() if v is not None}
    # 标记"去过"但没给日期时，自动填今天
    if changes.get("status") == "visited" and "visit_date" not in changes:
        changes["visit_date"] = date.today().isoformat()
    result = db.my_cafes.update_one({"_id": ObjectId(my_id)}, {"$set": changes})
    if result.matched_count == 0:
        raise HTTPException(404, "기록을 찾을 수 없어요")
    return {"ok": True}


@app.delete("/my-cafes/{my_id}")
def delete_my_cafe(my_id: str):
    result = db.my_cafes.delete_one({"_id": ObjectId(my_id)})
    if result.deleted_count == 0:
        raise HTTPException(404, "기록을 찾을 수 없어요")
    return {"ok": True}


# ---------- 统计 ----------
@app.get("/stats")
def stats():
    # 상태별 개수 = SELECT status, COUNT(*) FROM my_cafes GROUP BY status
    counts = {r["_id"]: r["n"] for r in db.my_cafes.aggregate([
        {"$group": {"_id": "$status", "n": {"$sum": 1}}}])}

    # 다녀온 카페를 지역별 / 스타일별로 세기 = JOIN + GROUP BY + ORDER BY
    visited_join = [
        {"$match": {"status": "visited"}},
        {"$lookup": {"from": "cafes", "localField": "cafe_id", "foreignField": "cafe_id", "as": "cafe"}},
        {"$unwind": "$cafe"},
    ]
    by_area = {r["_id"]: r["n"] for r in db.my_cafes.aggregate(visited_join + [
        {"$group": {"_id": "$cafe.area", "n": {"$sum": 1}}},
        {"$sort": {"n": -1}}])}
    by_style = {r["_id"]: r["n"] for r in db.my_cafes.aggregate(visited_join + [
        {"$unwind": "$cafe.styles"},                                       # 스타일이 여러 개면 하나씩 펼치기
        {"$group": {"_id": "$cafe.styles", "n": {"$sum": 1}}},
        {"$sort": {"n": -1}}])}
    return {"want": counts.get("want", 0), "visited": counts.get("visited", 0),
            "by_area": by_area, "by_style": by_style}
