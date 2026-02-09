from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
import io
import re
import json
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from pypdf import PdfReader, PdfWriter

app = FastAPI()

# ■ PDF生成機能（ロジックは同じ）
def create_pdf(name, birthday, salary):
    packet = io.BytesIO()
    c = canvas.Canvas(packet, pagesize=A4)
    
    # フォント設定（クラウド対応版）
    try:
        # 同じフォルダにある ipaexg.ttf を読み込む
        pdfmetrics.registerFont(TTFont('IPAexGothic', 'ipaexg.ttf'))
        c.setFont('IPAexGothic', 11)
    except Exception as e:
        print(f"フォント読み込みエラー: {e}")
        c.setFont("Helvetica", 11) # 最悪の場合は英語フォントで逃げる

    # データの掃除（数字だけ抜き出す）
    salary_str = str(salary)
    salary_clean = re.sub(r'[^\d]', '', salary_str)
    if not salary_clean: salary_clean = "0"
    salary_int = int(salary_clean)

    # 座標指定
    c.drawString(120, 650, str(name))
    c.drawString(250, 650, str(birthday))
    c.drawString(400, 500, f"{salary_int:,}")

    c.save()
    packet.seek(0)
    
    try:
        existing_pdf = PdfReader(open("template.pdf", "rb"))
        output = PdfWriter()
        page = existing_pdf.pages[0]
        page.merge_page(PdfReader(packet).pages[0])
        output.add_page(page)
        
        output_path = "final_result.pdf"
        with open(output_path, "wb") as f:
            output.write(f)
        return output_path
    except FileNotFoundError:
        return None

# ■ 無敵のAPI窓口（どんなデータでも受け取る！）
@app.post("/generate-pdf/")
async def generate_pdf_endpoint(request: Request):
    # 1. 生のデータを文字として受け取る
    body_bytes = await request.body()
    body_text = body_bytes.decode('utf-8')
    print(f"★届いたデータ: {body_text}")  # ログ確認用

    # 2. 余計なマークダウン（```json など）を消去する
    clean_text = body_text.replace("```json", "").replace("```", "").strip()

    # 3. 無理やりJSONに戻す
    try:
        data = json.loads(clean_text)
    except json.JSONDecodeError:
        return JSONResponse(status_code=400, content={"error": "JSONとして読めませんでした", "received": body_text})

    # 4. データを取り出す（無ければ空文字を入れる）
    name = data.get("name", "名無し")
    birthday = data.get("birthday", "不明")
    salary = data.get("salary", "0")

    # 5. PDF作成
    pdf_path = create_pdf(name, birthday, salary)
    
    if pdf_path:
        return FileResponse(pdf_path, filename="shikaku_syutoku.pdf", media_type="application/pdf")
    else:
        return {"error": "テンプレートが見つかりません"}