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

# --- 1. 設定エリア（ここをいじるだけで新しい書類に対応できる！） ---

# フォント設定
FONT_PATH = "IPAexfont00401/ipaexg.ttf"
FONT_NAME = "IPAexGothic"

# 【重要】書類のレイアウト定義
# "項目名": (X座標, Y座標, フォントサイズ)
# ※将来的にここを「外部ファイル」や「Excel」から読み込むようにすれば、
#   エンジニアじゃなくても修正できるようになります。
FORM_LAYOUTS = {
    "default_form": {  # デフォルトの申請書
        "name":     {"x": 150, "y": 700, "size": 16}, # 名前は大きく
        "birthday": {"x": 150, "y": 650, "size": 12},
        "salary":   {"x": 150, "y": 600, "size": 12},
        # ここにどんどん足していける
        "memo":     {"x": 50,  "y": 500, "size": 10}, 
    }
}

# --- 2. データ構造の定義 ---
class UserData(BaseModel):
    name: str
    birthday: str
    salary: int

# --- 3. ロジックエリア（ここはもう触らなくていい） ---

# GCS設定
GCS_BUCKET_NAME = "pocket-roumu-storage"
CREDENTIALS_JSON = os.environ.get("GOOGLE_CREDENTIALS_JSON")

if CREDENTIALS_JSON:
    with open("google_credentials.json", "w") as f:
        f.write(CREDENTIALS_JSON)
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = "google_credentials.json"

@app.get("/")
def read_root():
    return {"status": "ok", "mode": "Template Engine Ready"}

@app.post("/generate-pdf/")
async def generate_pdf(data: UserData):
    try:
        # PDFファイル名の生成
        filename = f"result_{uuid.uuid4()}.pdf"
        
        # キャンバスの作成
        c = canvas.Canvas(filename, pagesize=A4)
        
        # フォント登録（あれば）
        if os.path.exists(FONT_PATH):
            pdfmetrics.registerFont(TTFont(FONT_NAME, FONT_PATH))
            c.setFont(FONT_NAME, 12)
        else:
            c.setFont("Helvetica", 12) # フォントがない場合の保険

        # --- ★ここが「自動化」のキモ ---
        # 定義されたレイアウト情報を取り出す
        layout = FORM_LAYOUTS["default_form"]

        # 1. 枠線や説明文を描画（本来はテンプレート画像を読み込むが、今は簡易描画）
        c.drawString(50, 800, "【神・社労士】雇用手続書類生成システム")
        c.line(50, 780, 500, 780)
        
        c.drawString(50, 700, "氏　名：")
        c.drawString(50, 650, "生年月日：")
        c.drawString(50, 600, "給与月額：")

        # 2. ユーザーのデータを「定義通り」に配置する
        # name
        conf = layout["name"]
        c.setFont(FONT_NAME, conf["size"])
        c.drawString(conf["x"], conf["y"], data.name)

        # birthday
        conf = layout["birthday"]
        c.setFont(FONT_NAME, conf["size"])
        c.drawString(conf["x"], conf["y"], data.birthday)

        # salary
        conf = layout["salary"]
        c.setFont(FONT_NAME, conf["size"])
        # 3桁区切りのフォーマットもここで自動化
        formatted_salary = "{:,} 円".format(data.salary)
        c.drawString(conf["x"], conf["y"], formatted_salary)
        
        # 保存
        c.save()

        # GCSへアップロード
        storage_client = storage.Client()
        bucket = storage_client.bucket(GCS_BUCKET_NAME)
        blob = bucket.blob(filename)
        blob.upload_from_filename(filename)

        # 署名付きURLの発行
        download_url = blob.generate_signed_url(
            version="v4",
            expiration=3600,
            method="GET"
        )

        return {
            "status": "success",
            "message": "Template-based PDF created",
            "download_url": download_url
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))