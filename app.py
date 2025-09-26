import os
import uuid
import re
import PyPDF2
from flask import Flask, request, render_template, send_from_directory, url_for
from werkzeug.utils import secure_filename

from PyPDF2 import PdfReader
PdfReader.strict = False

app = Flask(__name__)

# --- KONFIGURASI ---
UPLOAD_FOLDER = 'uploads'
GENERATED_FOLDER = 'generated_pages'
IMAGE_FOLDER = 'static/img_soal' # Folder untuk menyimpan gambar
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['GENERATED_FOLDER'] = GENERATED_FOLDER
app.config['IMAGE_FOLDER'] = IMAGE_FOLDER

# Membuat semua folder yang dibutuhkan jika belum ada
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(GENERATED_FOLDER, exist_ok=True)
os.makedirs(IMAGE_FOLDER, exist_ok=True)

def allowed_file(filename):
    """Fungsi untuk memeriksa ekstensi file yang diizinkan."""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Fungsi parsing tidak perlu diubah, karena tag gambar dianggap sebagai teks biasa
def parse_text_content(content):
    lines = content.strip().split('\n')
    header = {}
    questions = []
    parsing_state = 'HEADER'
    current_question_lines = []
    question_start_pattern = re.compile(r'^\s*\d+\.\s*')

    for line in lines:
        stripped_line = line.strip()
        if parsing_state == 'HEADER' and question_start_pattern.match(line):
            parsing_state = 'QUESTIONS'
        
        if parsing_state == 'HEADER':
            if ':' in line:
                key, value = line.split(':', 1)
                header[key.strip()] = value.strip()
            continue

        if question_start_pattern.match(line):
            if current_question_lines:
                questions.append("\n".join(current_question_lines))
            question_text = question_start_pattern.sub('', line, 1).strip()
            current_question_lines = [question_text] if question_text else []
        elif stripped_line:
            current_question_lines.append(stripped_line)

    if current_question_lines:
        questions.append("\n".join(current_question_lines))
        
    return {'header': header, 'questions': questions}

# ===================================================================
# FUNGSI GENERATOR HTML YANG DIMODIFIKASI UNTUK MENANGANI GAMBAR
# ===================================================================
def generate_html_page(data, filename):
    header_info = data.get('header', {})
    questions = data.get('questions', [])

    subject = header_info.get('MATA PELAJARAN', 'Ujian').upper()
    class_level = header_info.get('KELAS', '').upper()
    
    main_title = f"SOAL {subject}"
    if class_level: main_title += f" KELAS {class_level}"

    school_name = "SMK AL FALAH TANJUNGJAYA"
    logo_url = url_for('static', filename='logosmkaf.jpg')

    html_content = f"""
    <!DOCTYPE html>
    <html lang="id">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{main_title}</title>
        <link href="https://fonts.googleapis.com/css2?family=Roboto:wght@400;500;700&display=swap" rel="stylesheet">
        <style>
            body {{ font-family: 'Roboto', sans-serif; margin: 0; padding: 20px; background-color: #f4f7f6; display: flex; flex-direction: column; align-items: center; color: #333; -webkit-user-select: none; /* Safari */
        -ms-user-select: none; /* IE 10+ and Edge */
        user-select: none; /* Standard syntax */}}
            .main-container {{ width: 100%; max-width: 800px; padding: 20px; background: #ffffff; border-radius: 8px; box-shadow: 0 4px 15px rgba(0, 0, 0, 0.05); }}
            .header {{ text-align: center; margin-bottom: 2em; }}
            .header img {{ width: 80px; height: auto; margin-bottom: 10px; }}
            .header h1 {{ font-size: 1.8em; color: #2c3e50; margin: 0.5em 0 0.2em; font-weight: 700; }}
            .header p {{ font-size: 1.1em; color: #7f8c8d; margin: 0; }}
            .question-card {{ background-color: #e0f2f7; border-radius: 8px; padding: 1.5em; margin-bottom: 1.5em; box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08); line-height: 1.7; }}
            .question-card p {{ margin: 0 0 0.5em 0; padding: 0; }}
            .question-card ul {{ margin-top: 0.5em; padding-left: 1.7em; list-style-type: '- '; }}
            .question-card ul li {{ margin-bottom: 0.5em; }}
            .question-card img {{ max-width: 100%; height: auto; border-radius: 4px; margin-top: 1em; margin-bottom: 1em; }}
        </style>
    </head>
    <body>
        <div class="main-container">
            <div class="header">
                <img src="{logo_url}" alt="Logo Sekolah">
                <h1>{main_title}</h1>
                <p>{school_name}</p>
            </div>
    """
    
    for i, q_text in enumerate(questions):
        # --- LOGIKA BARU: GANTI TAG GAMBAR DENGAN <img> HTML ---
        def replace_image_tag(match):
            image_filename = match.group(1).strip()
            # Membuat URL yang benar untuk gambar di folder static
            image_url = url_for('static', filename=f'img_soal/{image_filename}')
            return f'<img src="{image_url}" alt="{image_filename}">'

        # Menggunakan regex untuk mencari dan mengganti semua tag [GAMBAR: ...]
        q_text_with_images = re.sub(r'\[GAMBAR:\s*([^\]]+)\s*\]', replace_image_tag, q_text)
        
        lines = q_text_with_images.strip().split('\n')
        main_question_parts, sub_points = [], []
        
        for line in lines:
            clean_line = line.strip()
            if clean_line.startswith('-'):
                sub_points.append(clean_line.lstrip('-').strip())
            else:
                main_question_parts.append(clean_line)
        
        main_question_html = " ".join(main_question_parts)
        
        html_content += f"""
            <div class="question-card">
                <p><strong>{i+1}.</strong> {main_question_html}</p>
        """
        
        if sub_points:
            html_content += "<ul>"
            for sp in sub_points: html_content += f"<li>{sp}</li>"
            html_content += "</ul>"
        
        html_content += "</div>"

    html_content += "</div></body></html>"

    filepath = os.path.join(app.config['GENERATED_FOLDER'], filename)
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(html_content)


@app.route('/', methods=['GET', 'POST'])
def upload_file():
    if request.method == 'POST':
        # 1. Proses file soal (.txt/.pdf)
        if 'file' not in request.files or request.files['file'].filename == '':
            return "File soal belum dipilih!"
        
        file_soal = request.files['file']
        
        if not allowed_file(file_soal.filename):
            return "Format file soal tidak diizinkan!"

        filename_soal = secure_filename(file_soal.filename)
        filepath_soal = os.path.join(app.config['UPLOAD_FOLDER'], filename_soal)
        file_soal.save(filepath_soal)
        
        # 2. Proses file gambar (jika ada)
        uploaded_images = request.files.getlist('images')
        for image in uploaded_images:
            if image and image.filename != '' and allowed_file(image.filename):
                filename_gambar = secure_filename(image.filename)
                image.save(os.path.join(app.config['IMAGE_FOLDER'], filename_gambar))

        # 3. Ekstrak teks dari file soal
        content = ""
        if filename_soal.lower().endswith('.txt'):
            with open(filepath_soal, 'r', encoding='utf-8') as f:
                content = f.read()
        elif filename_soal.lower().endswith('.pdf'):
            with open(filepath_soal, 'rb') as f:
                try:
                    reader = PyPDF2.PdfReader(f)
                    for page in reader.pages: content += page.extract_text() + "\n"
                except Exception as e: return f"Gagal membaca file PDF. Error: {e}"

        # 4. Generate Halaman HTML
        parsed_data = parse_text_content(content)
        unique_html_filename = f"{uuid.uuid4().hex}.html"
        generate_html_page(parsed_data, unique_html_filename)
        link = url_for('serve_generated_page', filename=unique_html_filename, _external=True)

        return render_template('result.html', link=link)

    return render_template('index.html')


@app.route('/soal/<filename>')
def serve_generated_page(filename):
    return send_from_directory(app.config['GENERATED_FOLDER'], filename)

# if __name__ == '__main__':
#     app.run(debug=True)