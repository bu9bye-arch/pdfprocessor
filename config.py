import os
from pathlib import Path

class Config:
    TESSERACT_CMD = str(Path(__file__).resolve().parent / 'tesseract-ocr' / 'tesseract.exe')
    DEMO_MODE = False
    DPI = 300
    OUTPUT_QUALITY = 95
    POPPLER_PATH = r''
    OCR_CONFIG = '--oem 3 --psm 6'
    OCR_LANG = 'eng'
    EXCEL_HEADERS = ['区域1','区域2','区域3-1','区域3-2','区域3-3','区域4']

    @classmethod
    def get_tesseract_path(cls):
        common_paths = [
            r'C:\Program Files\Tesseract-OCR\tesseract.exe',
            r'C:\Users\%USERNAME%\AppData\Local\Tesseract-OCR\tesseract.exe',
            r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
        ]
        local_path = Path(__file__).resolve().parent / 'tesseract-ocr' / 'tesseract.exe'
        if local_path.exists():
            return str(local_path)
        # 尝试上级目录的现有仓库中的 tesseract-ocr
        candidates = [
            Path(__file__).resolve().parent.parent / '2025.11.13-pdf-v2test' / 'tesseract-ocr' / 'tesseract.exe',
            Path(__file__).resolve().parent.parent / '2025.11.13-pdf-v1' / 'tesseract-ocr' / 'tesseract.exe',
        ]
        for p in candidates:
            if os.path.exists(str(p)):
                return str(p)
        for path in common_paths:
            expanded_path = os.path.expandvars(path)
            if os.path.exists(expanded_path):
                return expanded_path
        return cls.TESSERACT_CMD

    @classmethod
    def validate_tesseract(cls):
        tesseract_path = cls.get_tesseract_path()
        return os.path.exists(tesseract_path)