# CafeLog

## 文件说明
- `cafes.json`：79 家咖啡店数据（含 Kakao 地图链接）
- `db.py`：连接 MongoDB（Railway 用环境变量 MONGO_URI / MYDB，自己电脑读 mongo_config.py）
- `mongo_config.py`：自己电脑用的连接信息（和 HW3 同一个课程数据库）
- `api.py`：FastAPI 服务器（搜索、收藏、修改、删除、统计）
- `app.py`：Streamlit 界面（API 地址读环境变量 API_URL，默认 http://localhost:8000）
- `static/images/`：每家 2–3 张：NN.jpg 甜品 / NN_1.jpg 店内 / NN_2.jpg 门头
- `start.sh` / `railway.json`：Railway 部署用（老师模板，ROLE=ui 开界面，否则开 API）
- `start.command`：自己电脑上一键检查

## 自己电脑上运行
先将 `mongo_config.example.py` 复制为 `mongo_config.py`，填写自己的数据库连接信息。真实配置已由 `.gitignore` 排除，不要上传。

```bash
bash start.command
```
每次启动只补充 cafes.json 中缺少的咖啡店，保留已有数据库记录。连接真实 MongoDB 失败时会停止，不使用临时数据库。

部署时：API 服务设置 MONGO_URI、MYDB=s2444034db；UI 服务设置 ROLE=ui、API_URL=老师提供的 API 服务地址。PORT 由平台提供，启动命令为 bash start.sh。
