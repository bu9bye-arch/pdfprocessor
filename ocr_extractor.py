import os
import logging
import cv2
import numpy as np
from PIL import Image

try:
    import pytesseract
    PYTESSERACT_AVAILABLE = True
except ImportError:
    PYTESSERACT_AVAILABLE = False

import fitz
try:
    # 优先使用同目录下的 config（final/config.py）
    from config import Config
except Exception:
    class Config:
        @classmethod
        def get_tesseract_path(cls):
            import os
            from pathlib import Path
            local = Path(__file__).resolve().parent / 'tesseract-ocr' / 'tesseract.exe'
            if local.exists():
                return str(local)
            # 尝试上级目录的已知路径
            candidates = [
                Path(__file__).resolve().parent.parent / '2025.11.13-pdf-v2test' / 'tesseract-ocr' / 'tesseract.exe',
                Path(__file__).resolve().parent.parent / '2025.11.13-pdf-v1' / 'tesseract-ocr' / 'tesseract.exe',
                Path('C:/Program Files/Tesseract-OCR/tesseract.exe'),
                Path('C:/Program Files (x86)/Tesseract-OCR/tesseract.exe'),
            ]
            for p in candidates:
                if os.path.exists(str(p)):
                    return str(p)
            return str(local)

JSON_REGIONS = None
JSON_REF_WIDTH = None
JSON_REF_HEIGHT = None
try:
    import json
    json_path = 'selected_regions.json'
    if os.path.exists(json_path):
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        regions = data['regions'] if isinstance(data, dict) and 'regions' in data else data
        JSON_REGIONS = regions[:4]
        JSON_REF_WIDTH = data.get('reference_width') if isinstance(data, dict) else None
        JSON_REF_HEIGHT = data.get('reference_height') if isinstance(data, dict) else None
except Exception:
    JSON_REGIONS = None

class OCRExtractor:
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.ocr_available = bool(PYTESSERACT_AVAILABLE)
        try:
            tesseract_path = Config.get_tesseract_path()
            if os.path.exists(tesseract_path):
                pytesseract.pytesseract.tesseract_cmd = tesseract_path
                self.ocr_available = True
                self.logger.info(f"Tesseract OCR configured at: {tesseract_path}")
            else:
                self.logger.error(f"Tesseract not found at {tesseract_path}")
        except Exception as e:
            self.logger.error(f"Tesseract configuration error: {e}")

    def extract_data_from_pdf(self, pdf_path):
        try:
            doc = fitz.open(pdf_path)
            if doc.page_count == 0:
                return None
            page = doc.load_page(0)
            matrix = fitz.Matrix(300/72, 300/72)
            pix = page.get_pixmap(matrix=matrix)
            if pix.alpha:
                pix = fitz.Pixmap(fitz.csRGB, pix)
            image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            return self._extract_data_from_image(image)
        except Exception:
            return None

    def _extract_data_from_image(self, image):
        try:
            opencv_image = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
            height, width = opencv_image.shape[:2]
            coords = self._get_coordinates(height, width)
            extracted_data = {}
            recipient_name_region = self._extract_region(opencv_image, coords['recipient_name']) if 'recipient_name' in coords else None
            if recipient_name_region is not None:
                recipient_name = self._perform_ocr(recipient_name_region)
                extracted_data['recipient_name'] = self._clean_text(recipient_name)
            address1_region = self._extract_region(opencv_image, coords['address_line1']) if 'address_line1' in coords else None
            if address1_region is not None:
                address1 = self._perform_ocr(address1_region)
                extracted_data['address_line1'] = self._clean_text(address1)
            address2_region = self._extract_region(opencv_image, coords['address_line2']) if 'address_line2' in coords else None
            if address2_region is not None:
                address2 = self._perform_ocr(address2_region)
                city, state, zip_code = self._parse_address_line2(address2)
                extracted_data['city'] = city
                extracted_data['state'] = state
                extracted_data['zip_code'] = zip_code
            tracking_region = self._extract_region(opencv_image, coords['tracking_number']) if 'tracking_number' in coords else None
            if tracking_region is not None:
                tracking_number = self._perform_ocr(tracking_region)
                extracted_data['tracking_number'] = self._clean_tracking_number(tracking_number)
            return extracted_data
        except Exception:
            return None

    def _get_coordinates(self, image_height, image_width):
        if JSON_REGIONS:
            scaled = {}
            if JSON_REF_WIDTH and JSON_REF_HEIGHT and JSON_REF_WIDTH > 0 and JSON_REF_HEIGHT > 0:
                sx = image_width / JSON_REF_WIDTH
                sy = image_height / JSON_REF_HEIGHT
            else:
                sx = 1.0
                sy = 1.0
            for i, r in enumerate(JSON_REGIONS):
                key = f"roi{i+1}"
                x1 = int(r['x1'] * sx)
                x2 = int(r['x2'] * sx)
                y1 = int(r['y1'] * sy)
                y2 = int(r['y2'] * sy)
                scaled[key] = {'x_start': x1, 'x_end': x2, 'y_start': y1, 'y_end': y2}
            return scaled
        base_coords = {
            'recipient_name': {'y_start': 400, 'y_end': 450, 'x_start': 100, 'x_end': 500},
            'address_line1': {'y_start': 450, 'y_end': 500, 'x_start': 100, 'x_end': 500},
            'address_line2': {'y_start': 500, 'y_end': 550, 'x_start': 100, 'x_end': 500},
            'city': {'y_start': 550, 'y_end': 600, 'x_start': 100, 'x_end': 350},
            'state': {'y_start': 550, 'y_end': 600, 'x_start': 360, 'x_end': 420},
            'zip_code': {'y_start': 550, 'y_end': 600, 'x_start': 430, 'x_end': 550},
            'tracking_number': {'y_start': 650, 'y_end': 700, 'x_start': 200, 'x_end': 600}
        }
        scale_y = image_height / 3300
        scale_x = image_width / 2550
        scaled_coords = {}
        for region, coords in base_coords.items():
            scaled_coords[region] = {
                'y_start': int(coords['y_start'] * scale_y),
                'y_end': int(coords['y_end'] * scale_y),
                'x_start': int(coords['x_start'] * scale_x),
                'x_end': int(coords['x_end'] * scale_x)
            }
        return scaled_coords

    def _extract_region(self, image, coords):
        return image[coords['y_start']:coords['y_end'], coords['x_start']:coords['x_end']]

    def _perform_ocr(self, image_region):
        try:
            if not self.ocr_available:
                return ""
            processed_image = self._preprocess_for_ocr(image_region)
            text = pytesseract.image_to_string(processed_image, lang='eng', config='--oem 3 --psm 6')
            return text.strip()
        except Exception:
            return ""

    def _preprocess_for_ocr(self, image):
        try:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            _, thresh = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY)
            denoised = cv2.medianBlur(thresh, 3)
            enhanced = cv2.equalizeHist(denoised)
            return enhanced
        except Exception:
            return image

    def _clean_text(self, text):
        if not text:
            return ""
        text = ' '.join(text.split())
        text = text.replace('|', 'I').replace(']', 'I').replace('[', 'I')
        return text.strip().upper()

    def _parse_address_line2(self, text):
        if not text:
            return "", "", ""
        text = text.strip()
        import re
        zip_pattern = r'(\d{5}(?:-\d{4})?)'
        zip_match = re.search(zip_pattern, text)
        zip_code = zip_match.group(1) if zip_match else ""
        if zip_code:
            text = text.replace(zip_code, '').strip()
        state_pattern = r'([A-Z]{2})'
        state_match = re.search(state_pattern, text)
        state = state_match.group(1) if state_match else ""
        if state:
            text = text.replace(state, '').strip()
        city = text.replace(',', '').strip()
        return city, state, zip_code

    def _clean_tracking_number(self, text):
        if not text:
            return ""
        tracking = text.replace(' ', '').replace('-', '')
        if len(tracking) == 20 and tracking.isdigit():
            return ' '.join([tracking[i:i+4] for i in range(0, 20, 4)])
        return text.strip()