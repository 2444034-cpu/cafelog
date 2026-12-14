# Railway 使用环境变量；本机使用 mongo_config.py。
import os
from pymongo import MongoClient
from pymongo.errors import PyMongoError


def get_db():
    uri = os.environ.get("MONGO_URI")
    name = os.environ.get("MYDB")
    if not uri:
        from mongo_config import MONGO_URI, MYDB
        uri = MONGO_URI
        name = name or MYDB
    if not name:
        raise RuntimeError("MYDB 데이터베이스 이름을 설정해 주세요.")
    client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    try:
        client[name].list_collection_names()
    except PyMongoError as error:
        client.close()
        raise RuntimeError(
            "MongoDB 연결 실패: " + type(error).__name__
            + ". MONGO_URI와 MYDB 설정을 확인해 주세요."
        ) from None
    print("[CafeLog] MongoDB 연결 OK", flush=True)
    return client[name]
