from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from reportlab.pdfgen import canvas
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
import os
import uuid
import json
from google.cloud import storage
from google.oauth2 import service_account
from datetime import timedelta

app = FastAPI()

# ★ここにあなたのバケット名を入れる
BUCKET_NAME = "pocket-roumu-storage"

class UserData(BaseModel):
    name: str
    birthday: str
    salary: int

def get_gcs_credentials():
    """認証情報を取得する関数（ローカルとクラウドの両対応）"""
    # 1. ローカルに key.json がある場合（開発用）
    if os.path.exists("key.json"):
        return service_account.Credentials.from_service_account_file("key.json")
    
    # 2. Render環境変数に JSON がある場合（本番用）
    creds_json = os.environ.get("GOOGLE_CREDENTIALS_JSON")
    if creds_json:
        creds_dict = json.loads(creds_json)
        return service_account.Credentials.from_service_account_info(creds_dict)
    
    return None

def upload_to_gcs(file_path, destination_blob_name):
    """Google Cloud Storageにアップロードして署名付きURLを取得"""
    creds = get_gcs_credentials()
    if not creds:
        raise Exception("Googleクラウドの認証情報が見つかりません！")

    storage_client = storage.Client(credentials=creds)
    bucket = storage_client.bucket(BUCKET_NAME)
    blob = bucket.blob(destination_blob_name)

    # アップロード
    blob.upload_from_filename(file_path)

    # ダウンロード用URLの発行（有効期限1時間）
    url = blob.generate_signed_url(
        version="v4",
        expiration=timedelta(hours=1),
        method="GET"
    )
    return url

@app.post("/generate-pdf/")
async def generate_pdf(data: UserData):
    try:
        # 1. PDFを作成
        filename = f"result_{uuid.uuid4()}.pdf"
        c = canvas.Canvas(filename)

        # フォント設定
        try:
            pdfmetrics.registerFont(TTFont('IPAexGothic', 'ipaexg.ttf'))
            c.setFont('IPAexGothic', 11)
        except:
            c.setFont("Helvetica", 11)

        # データを書き込む（座標は調整済み）
        c.drawString(120, 650, str(data.name))
        c.drawString(250, 650, str(data.birthday))
        c.drawString(400, 650, f"{data.salary:,}")

        c.save()

        # 2. クラウド倉庫(GCS)にアップロード
        try:
            download_url = upload_to_gcs(filename, filename)
        except Exception as e:
            print(f"アップロードエラー: {e}")
            raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

        # 3. 使い終わったローカルのPDFは消す（お掃除）
        if os.path.exists(filename):
            os.remove(filename)

        # 4. URLをDifyに返す
        return {
            "status": "success",
            "message": "PDF created and uploaded",
            "download_url": download_url
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))