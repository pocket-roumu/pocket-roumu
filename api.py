from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.pagesizes import A4
import os
import uuid
from google.cloud import storage
import json

app = FastAPI()

# --- 1. 設定エリア ---
FONT_PATH = "IPAexfont00401/ipaexg.ttf"
FONT_NAME = "IPAexGothic"

# レイアウト定義
FORM_LAYOUTS = {
    "default_form": {
        "name":     {"x": 150, "y": 700, "size": 16},
        "birthday": {"x": 150, "y": 650, "size": 12},
        "salary":   {"x": 150, "y": 600, "size": 12},
    }
}

class UserData(BaseModel):
    name: str
    birthday: str
    salary: int

# GCS設定
GCS_BUCKET_NAME = "pocket-roumu-storage"
CREDENTIALS_JSON = os.environ.get("GOOGLE_CREDENTIALS_JSON")

if CREDENTIALS_JSON:
    with open("google_credentials.json", "w") as f:
        f.write(CREDENTIALS_JSON)
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = "google_credentials.json"

@app.get("/")
def read_root():
    return {"status": "ok", "mode": "Safe Mode"}

@app.post("/generate-pdf/")
async def generate_pdf(data: UserData):
    try:
        filename = f"result_{uuid.uuid4()}.pdf"
        c = canvas.Canvas(filename, pagesize=A4)
        
        # --- ★ここを修正（安全装置） ---
        # フォントが存在するか確認し、使うフォントを決める
        if os.path.exists(FONT_PATH):
            pdfmetrics.registerFont(TTFont(FONT_NAME, FONT_PATH))
            use_font = FONT_NAME  # 日本語フォントを使う
            print("Font found: Using IPAexGothic")
        else:
            use_font = "Helvetica" # 英語フォント（文字化けするがクラッシュはしない）
            print("Font NOT found: Using Helvetica fallback")

        # --- 描画開始 ---
        layout = FORM_LAYOUTS["default_form"]

        # 1. 枠線など
        # ※ここでも use_font を使う！
        c.setFont(use_font, 12)
        c.drawString(50, 800, "Human Resource Document System") # 英語にしておく（文字化け回避）
        c.line(50, 780, 500, 780)
        
        c.drawString(50, 700, "Name:")
        c.drawString(50, 650, "Birthday:")
        c.drawString(50, 600, "Salary:")

        # 2. データを埋め込む
        # name
        conf = layout["name"]
        c.setFont(use_font, conf["size"]) # ★ここがエラーの原因でした
        c.drawString(conf["x"], conf["y"], str(data.name))

        # birthday
        conf = layout["birthday"]
        c.setFont(use_font, conf["size"])
        c.drawString(conf["x"], conf["y"], str(data.birthday))

        # salary
        conf = layout["salary"]
        c.setFont(use_font, conf["size"])
        formatted_salary = "{:,} YEN".format(data.salary)
        c.drawString(conf["x"], conf["y"], formatted_salary)
        
        c.save()

        # GCSアップロード
        storage_client = storage.Client()
        bucket = storage_client.bucket(GCS_BUCKET_NAME)
        blob = bucket.blob(filename)
        blob.upload_from_filename(filename)

        download_url = blob.generate_signed_url(
            version="v4",
            expiration=3600,
            method="GET"
        )

        return {
            "status": "success",
            "message": "PDF created",
            "download_url": download_url
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))