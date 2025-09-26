import os
import sys

# Tambahkan path proyek Anda ke Python path
# Ganti 'SoalGenerator' dengan nama folder proyek Anda jika berbeda
project_path = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_path)

# Impor objek 'app' dari file app.py Anda
from app import app as application