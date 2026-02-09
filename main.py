import io
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from pypdf import PdfReader, PdfWriter

def create_overlay_pdf(data):
    """
    文字だけが書かれた透明なPDFをメモリ上で作成する関数
    """
    packet = io.BytesIO()
    # A4サイズでキャンバスを作成
    c = canvas.Canvas(packet, pagesize=A4)
    
    # 【重要】日本語フォントの設定（Windows標準のフォントを使う例）
    # Macの場合は "/System/Library/Fonts/..." 等に変える必要があります
    try:
        pdfmetrics.registerFont(TTFont('Gothic', 'C:/Windows/Fonts/msgothic.ttc'))
        c.setFont('Gothic', 11) # フォントサイズ11
    except:
        # フォントがない場合はデフォルト（日本語は文字化けしますが動作確認用）
        print("警告: 日本語フォントが見つかりません。デフォルトフォントを使用します。")
        c.setFont("Helvetica", 11)

    # === ここが職人技（座標指定） ===
    # (x, y) 座標で文字を配置します。左下が(0,0)です。
    # 実際の用紙に合わせてここを微調整するのがエンジニアの仕事です。
    
    # 例：氏名欄あたり
    c.drawString(120, 650, data['name']) 
    
    # 例：生年月日欄あたり
    c.drawString(250, 650, data['birthday'])
    
    # 例：報酬月額欄あたり
    c.drawString(400, 500, f"{data['salary']:,}") # カンマ区切り

    c.save()
    packet.seek(0)
    return packet

def merge_pdfs(template_path, output_path, data):
    """
    元PDFと、文字だけの透明PDFを合体させる関数
    """
    # 1. 元のPDFを読み込む
    existing_pdf = PdfReader(open(template_path, "rb"))
    output = PdfWriter()

    # 2. 文字だけのPDFを作る
    overlay_pdf = PdfReader(create_overlay_pdf(data))

    # 3. ページごとに合体（今回は1ページ目だけ処理）
    page = existing_pdf.pages[0]
    page.merge_page(overlay_pdf.pages[0])
    output.add_page(page)

    # 4. 保存
    with open(output_path, "wb") as fStream:
        output.write(fStream)
    
    print(f"成功！ '{output_path}' が作成されました。")

# === 実行部分 ===
if __name__ == "__main__":
    # Difyから送られてくる予定のデータ（テスト用）
    dummy_data = {
        "name": "テスト 太郎",
        "birthday": "昭和60年1月1日",
        "salary": 300000
    }
    
    # 実行！
    merge_pdfs("template.pdf", "result.pdf", dummy_data)