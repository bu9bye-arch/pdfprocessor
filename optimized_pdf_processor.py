#!/usr/bin/env python3
import os
import logging
import shutil
from pathlib import Path
from typing import List, Optional, Dict
import re
from PyPDF2 import PdfReader, PdfWriter
import fitz
from PIL import Image
import cv2
import numpy as np

class OptimizedPDFProcessor:
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.base_pdf_dir = "./pdf"
        self.single_pages_dir = "./pdf/单页PDF文件夹"
        self.processed_pages_dir = "./pdf/已处理PDF文件夹"
        self.output_excel_dir = "./pdf/表格输出文件夹"
        self.crops_dir = "./pdf/识别切图文件夹"
        self.logs_dir = "./pdf/日志文件夹"
        self._create_standard_directories()

    def _create_standard_directories(self):
        for d in [self.base_pdf_dir, self.single_pages_dir, self.processed_pages_dir, self.output_excel_dir, self.logs_dir, self.crops_dir]:
            os.makedirs(d, exist_ok=True)

    @staticmethod
    def _parse_primary_region_text(text: str) -> Dict[str, str]:
        if not text:
            return {'name': '', 'address': '', 'city': '', 'state': '', 'postal': ''}
        normalized = (text or '').replace('\r\n', '\n').replace('\r', '\n')
        lines = [line.strip() for line in normalized.split('\n') if line.strip()]
        if not lines:
            return {'name': '', 'address': '', 'city': '', 'state': '', 'postal': ''}
        name = lines[0]
        address_segments = lines[1:-1] if len(lines) > 2 else (lines[1:2] if len(lines) > 1 else [])
        address_line = ' '.join(address_segments).strip() if address_segments else ''
        location_line = lines[-1] if len(lines) > 1 else ''
        city = ''
        state = ''
        postal = ''
        if location_line:
            parts = [p for p in re.split(r'\s+', location_line.strip()) if p]
            if len(parts) >= 3:
                postal = parts[-1]
                state = parts[-2]
                city = ' '.join(parts[:-2]).strip()
            elif len(parts) == 2:
                state = parts[-1]
                city = parts[0]
            elif len(parts) == 1:
                city = parts[0]
        return {'name': name, 'address': address_line, 'city': city, 'state': state, 'postal': postal}

    def split_pdf_to_single_pages(self, pdf_path: str) -> List[str]:
        try:
            self.logger.info(f"开始拆分PDF文件: {pdf_path}")
            original_name = Path(pdf_path).stem
            with open(pdf_path, 'rb') as file:
                pdf_reader = PdfReader(file)
                total_pages = len(pdf_reader.pages)
                split_files = []
                for page_num in range(total_pages):
                    pdf_writer = PdfWriter()
                    pdf_writer.add_page(pdf_reader.pages[page_num])
                    output_filename = f"{original_name}_page_{page_num+1:03d}.pdf"
                    output_path = os.path.join(self.single_pages_dir, output_filename)
                    with open(output_path, 'wb') as output_file:
                        pdf_writer.write(output_file)
                    split_files.append(output_path)
            self.logger.info(f"PDF拆分完成，共生成 {len(split_files)} 个单页文件")
            return split_files
        except Exception as e:
            self.logger.error(f"PDF拆分失败: {str(e)}")
            return []

    def split_pdf_folder_to_single_pages(self, folder_path: str) -> Dict[str, List[str]]:
        try:
            self.logger.info(f"开始批量拆分PDF文件夹: {folder_path}")
            pdf_files = [os.path.join(folder_path, f) for f in os.listdir(folder_path) if f.lower().endswith('.pdf')]
            if os.path.exists(self.single_pages_dir):
                shutil.rmtree(self.single_pages_dir)
            os.makedirs(self.single_pages_dir, exist_ok=True)
            all_split_files: Dict[str, List[str]] = {}
            total_pages = 0
            for pdf_file in sorted(pdf_files):
                split_files = self.split_pdf_to_single_pages(pdf_file)
                all_split_files[os.path.basename(pdf_file)] = split_files
                total_pages += len(split_files)
            self.logger.info(f"批量PDF拆分完成，共处理 {len(pdf_files)} 个文件，生成 {total_pages} 个单页")
            return all_split_files
        except Exception as e:
            self.logger.error(f"批量PDF拆分失败: {str(e)}")
            return {}

    def convert_first_page_to_image(self, first_page_path: str) -> Optional[str]:
        try:
            page_name = Path(first_page_path).stem
            image_path = os.path.join(self.crops_dir, f"{page_name}.png")
            os.makedirs(self.crops_dir, exist_ok=True)
            doc = fitz.open(first_page_path)
            if doc.page_count > 0:
                page = doc.load_page(0)
                matrix = fitz.Matrix(300/72, 300/72)
                pix = page.get_pixmap(matrix=matrix)
                if pix.alpha:
                    pix = fitz.Pixmap(fitz.csRGB, pix)
                img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                img.save(image_path, 'PNG', quality=100, optimize=False)
                return image_path
            return None
        except Exception as e:
            self.logger.error(f"首页转换失败: {str(e)}")
            return None

    def process_all_pages_with_ocr(self, ocr_extractor, progress_callback=None) -> Dict[str, dict]:
        try:
            pdf_files = [os.path.join(self.single_pages_dir, f) for f in sorted(os.listdir(self.single_pages_dir)) if f.endswith('.pdf')]
            images_map: Dict[str, str] = {}
            for pdf_file in pdf_files:
                page_name = Path(pdf_file).stem
                image_path = os.path.join(self.crops_dir, f"{page_name}.png")
                if not os.path.exists(image_path):
                    doc = fitz.open(pdf_file)
                    if doc.page_count > 0:
                        page = doc.load_page(0)
                        matrix = fitz.Matrix(300/72, 300/72)
                        pix = page.get_pixmap(matrix=matrix)
                        if pix.alpha:
                            pix = fitz.Pixmap(fitz.csRGB, pix)
                        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                        img.save(image_path, 'PNG', quality=100, optimize=False)
                if os.path.exists(image_path):
                    images_map[pdf_file] = image_path
            all_results: Dict[str, dict] = {}
            total_files = len(pdf_files)
            for i, pdf_file in enumerate(pdf_files):
                if progress_callback:
                    progress = (i / total_files) * 100
                    progress_callback(progress, f"处理第 {i+1}/{total_files} 页: {Path(pdf_file).name}")
                image_path = images_map.get(pdf_file)
                if not image_path or not os.path.exists(image_path):
                    continue
                try:
                    img = cv2.imdecode(np.fromfile(image_path, dtype=np.uint8), cv2.IMREAD_COLOR)
                    if img is None:
                        img = cv2.imread(image_path)
                    if img is None:
                        continue
                except Exception:
                    continue
                height, width = img.shape[:2]
                coords = ocr_extractor._get_coordinates(height, width)
                page_stem = Path(pdf_file).stem
                out_dir = os.path.join(self.crops_dir, page_stem)
                os.makedirs(out_dir, exist_ok=True)
                extracted_data: Dict[str, str] = {}
                if 'roi1' in coords:
                    target_rois = [key for key in ['roi1', 'roi2'] if key in coords]
                    roi_raw_texts: Dict[str, str] = {}
                    roi_clean_texts: Dict[str, str] = {}
                    for key in target_rois:
                        region = coords.get(key)
                        if not region:
                            continue
                        y1, y2 = region['y_start'], region['y_end']
                        x1, x2 = region['x_start'], region['x_end']
                        crop = img[y1:y2, x1:x2]
                        if crop.size == 0:
                            continue
                        crop_path = os.path.join(out_dir, f"{key}.png")
                        try:
                            cv2.imencode('.png', crop)[1].tofile(crop_path)
                        except Exception:
                            cv2.imwrite(crop_path, crop)
                        raw_text = ocr_extractor._perform_ocr(crop)
                        roi_raw_texts[key] = raw_text or ''
                        roi_clean_texts[key] = ocr_extractor._clean_text(raw_text) if raw_text else ''
                    fields = self._parse_primary_region_text(roi_raw_texts.get('roi1', ''))
                    def norm(v: str) -> str:
                        return ocr_extractor._clean_text(v) if v else ''
                    extracted_data['roi1'] = norm(fields.get('name', ''))
                    extracted_data['roi2'] = norm(fields.get('address', ''))
                    extracted_data['roi3_1'] = norm(fields.get('city', ''))
                    extracted_data['roi3_2'] = norm(fields.get('state', ''))
                    extracted_data['roi3_3'] = norm(fields.get('postal', ''))
                    extracted_data['roi4'] = roi_clean_texts.get('roi2', '')
                else:
                    target_regions = ['recipient_name', 'address_line1', 'address_line2', 'city', 'state', 'zip_code']
                    for region_key in target_regions:
                        region = coords.get(region_key)
                        if not region:
                            continue
                        y1, y2 = region['y_start'], region['y_end']
                        x1, x2 = region['x_start'], region['x_end']
                        crop = img[y1:y2, x1:x2]
                        if crop.size == 0:
                            continue
                        crop_path = os.path.join(out_dir, f"{region_key}.png")
                        try:
                            cv2.imencode('.png', crop)[1].tofile(crop_path)
                        except Exception:
                            cv2.imwrite(crop_path, crop)
                        text = ocr_extractor._perform_ocr(crop)
                        if region_key == 'zip_code':
                            text = ocr_extractor._clean_text(text)
                        extracted_data[region_key] = ocr_extractor._clean_text(text)
                    if 'tracking_number' in coords:
                        tr = coords['tracking_number']
                        crop = img[tr['y_start']:tr['y_end'], tr['x_start']:tr['x_end']]
                        if crop.size != 0:
                            text = ocr_extractor._perform_ocr(crop)
                            extracted_data['tracking_number'] = ocr_extractor._clean_tracking_number(text)
                filename = Path(pdf_file).name
                all_results[filename] = extracted_data
            return all_results
        except Exception as e:
            self.logger.error(f"批量处理失败: {str(e)}")
            return {}

    def save_results_to_excel(self, results: Dict[str, dict], excel_writer) -> bool:
        try:
            if not results:
                return False
            folder_name = os.path.basename(self.current_pdf_folder) if hasattr(self, 'current_pdf_folder') else "PDF文件夹"
            merged_filename = f"{folder_name}_汇总数据.xlsx"
            merged_output_path = os.path.join(self.output_excel_dir, merged_filename)
            all_data = list(results.values())
            success = excel_writer.write_to_excel(all_data, merged_output_path)
            return bool(success)
        except Exception as e:
            self.logger.error(f"输出文件管理失败: {str(e)}")
            return False

    def copy_single_pages_to_processed(self) -> int:
        try:
            if not os.path.exists(self.single_pages_dir):
                return 0
            os.makedirs(self.processed_pages_dir, exist_ok=True)
            # 清理旧的处理目录
            for f in os.listdir(self.processed_pages_dir):
                p = os.path.join(self.processed_pages_dir, f)
                try:
                    if os.path.isfile(p) and f.lower().endswith('.pdf'):
                        os.remove(p)
                except Exception:
                    pass
            count = 0
            for f in sorted(os.listdir(self.single_pages_dir)):
                if f.lower().endswith('.pdf'):
                    src = os.path.join(self.single_pages_dir, f)
                    dst = os.path.join(self.processed_pages_dir, f)
                    shutil.copy2(src, dst)
                    count += 1
            self.logger.info(f"已将 {count} 个单页PDF复制到处理目录")
            return count
        except Exception as e:
            self.logger.error(f"复制单页到处理目录失败: {str(e)}")
            return 0

    def rename_pages_by_region33_prefix_from_excel(self, xlsx_path: str) -> int:
        try:
            from excel_reader import ExcelReader
            reader = ExcelReader()
            keys = reader.read_region33(Path(xlsx_path))
            files = [f for f in sorted(os.listdir(self.processed_pages_dir)) if f.lower().endswith('.pdf')]
            renamed = 0
            used = set()
            for i, fname in enumerate(files):
                prefix = ''
                if i < len(keys):
                    k = keys[i] or ''
                    s = re.sub(r'[^0-9]', '', str(k))
                    prefix = s[:5] if len(s) >= 5 else s
                base_prefix = prefix if prefix else Path(fname).stem
                new_name = (base_prefix or 'PAGE') + '.pdf'
                # 避免重复文件名
                candidate = new_name
                idx = 2
                while candidate in used or os.path.exists(os.path.join(self.processed_pages_dir, candidate)):
                    candidate = f"{base_prefix}-{idx}.pdf"
                    idx += 1
                src = os.path.join(self.processed_pages_dir, fname)
                dst = os.path.join(self.processed_pages_dir, candidate)
                if dst != src:
                    try:
                        if os.path.exists(dst):
                            os.remove(dst)
                        os.rename(src, dst)
                        renamed += 1
                    except Exception as e:
                        self.logger.error(f"重命名失败 {fname}→{candidate}: {str(e)}")
                        continue
                used.add(candidate)
            self.logger.info(f"已按区域3-3前缀重命名 {renamed} 个PDF")
            return renamed
        except Exception as e:
            self.logger.error(f"区域3-3重命名失败: {str(e)}")
            return 0

    def rename_single_pages(self, results: Dict[str, dict]) -> int:
        renamed = 0
        try:
            for pdf_filename, data in results.items():
                src_path = os.path.join(self.single_pages_dir, pdf_filename)
                if not os.path.exists(src_path):
                    continue
                base = Path(pdf_filename).stem
                region4_text = (data.get('roi4') or data.get('tracking_number') or '').strip()
                def safe(s: str) -> str:
                    s = s.strip()
                    s = re.sub(r'[<>:"/\\|?*]+', ' ', s)
                    s = re.sub(r'\s+', ' ', s)
                    s = re.sub(r'[^A-Za-z0-9 ]+', '', s)
                    s = s.strip()
                    return s[:100] if s else ''
                new_base = safe(region4_text) or safe(base) or "PAGE"
                new_name = f"{new_base}.pdf"
                if new_name == pdf_filename:
                    continue
                dst_path = os.path.join(self.single_pages_dir, new_name)
                if os.path.exists(dst_path) and dst_path != src_path:
                    os.remove(dst_path)
                os.rename(src_path, dst_path)
                renamed += 1
        except Exception as e:
            self.logger.error(f"重命名失败: {str(e)}")
        return renamed

    def rename_single_pages_and_update_results(self, results: Dict[str, dict]) -> (int, Dict[str, dict]):
        renamed = 0
        new_results: Dict[str, dict] = {}
        try:
            for pdf_filename, data in results.items():
                src_path = os.path.join(self.single_pages_dir, pdf_filename)
                if not os.path.exists(src_path):
                    # 如果源文件不存在，可能已被其他流程重命名，保留原键
                    new_results[pdf_filename] = data
                    continue
                base = Path(pdf_filename).stem
                region4_text = (data.get('roi4') or data.get('tracking_number') or '').strip()
                def safe(s: str) -> str:
                    s = s.strip()
                    s = re.sub(r'[<>:"/\\|?*]+', ' ', s)
                    s = re.sub(r'\s+', ' ', s)
                    s = re.sub(r'[^A-Za-z0-9 ]+', '', s)
                    s = s.strip()
                    return s[:100] if s else ''
                new_base = safe(region4_text) or safe(base) or "PAGE"
                new_name = f"{new_base}.pdf"
                if new_name == pdf_filename:
                    new_results[pdf_filename] = data
                    continue
                dst_path = os.path.join(self.single_pages_dir, new_name)
                if os.path.exists(dst_path) and dst_path != src_path:
                    os.remove(dst_path)
                os.rename(src_path, dst_path)
                renamed += 1
                new_results[new_name] = data
        except Exception as e:
            self.logger.error(f"重命名失败: {str(e)}")
        # 将未处理的条目也补充到 new_results
        for k, v in results.items():
            if k not in new_results:
                new_results[k] = v
        return renamed, new_results

    def save_results_to_csv(self, results: Dict[str, dict], excel_writer, output_file: Optional[str] = None) -> bool:
        try:
            if output_file is None:
                output_file = os.path.join(self.logs_dir, "extracted_data.csv")
            data_list = [data for _, data in results.items()]
            return bool(excel_writer.write_to_csv(data_list, output_file))
        except Exception as e:
            self.logger.error(f"生成CSV文件失败: {str(e)}")
            return False

    def cleanup_temp_files(self):
        try:
            removed = 0
            if os.path.exists(self.single_pages_dir):
                for file in os.listdir(self.single_pages_dir):
                    if file.lower().endswith('.png'):
                        file_path = os.path.join(self.single_pages_dir, file)
                        os.remove(file_path)
                        removed += 1
            if os.path.exists(self.crops_dir):
                shutil.rmtree(self.crops_dir, ignore_errors=True)
                os.makedirs(self.crops_dir, exist_ok=True)
        except Exception as e:
            self.logger.error(f"清理临时文件失败: {str(e)}")

    def _normalize_zip_key(self, key: str) -> str:
        m = re.search(r"\b(\d{5})\b", key or '')
        if m:
            return m.group(1)
        if key:
            left = (key.split('-', 1)[0]).strip()
            m2 = re.search(r"(\d{5})", left)
            if m2:
                return m2.group(1)
        s = (key or '').strip()
        s = re.sub(r'[^0-9]', '', s)
        return s[:5] if len(s) >= 5 else s

    def _load_enhanced_regions(self) -> Optional[dict]:
        try:
            import json
            p = Path('enhanced_regions.json')
            if p.exists():
                with open(p, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                regions = data.get('regions') or []
                # 首选原始图像尺寸
                imgd = data.get('image_dimensions') or {}
                ref_w = int(imgd.get('width') or 0)
                ref_h = int(imgd.get('height') or 0)
                # 次选 reference_* 字段
                if not ref_w or not ref_h:
                    ref_w = int(data.get('reference_width') or 0)
                    ref_h = int(data.get('reference_height') or 0)
                # 再次回退 max_dimensions/scale_factor 推导
                if not ref_w or not ref_h:
                    maxd = data.get('max_dimensions') or {}
                    sf = float(data.get('scale_factor') or 1.0)
                    try:
                        ref_w = int((maxd.get('width') or 0) / sf) if sf > 0 else int(maxd.get('width') or 0)
                        ref_h = int((maxd.get('height') or 0) / sf) if sf > 0 else int(maxd.get('height') or 0)
                    except Exception:
                        ref_w = int(maxd.get('width') or 0)
                        ref_h = int(maxd.get('height') or 0)
                return {'regions': regions, 'ref_w': ref_w or 2550, 'ref_h': ref_h or 3300}
            # 回退使用 selected_regions.json 的前两个区域
            sp = Path('selected_regions.json')
            if sp.exists():
                with open(sp, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                regions = data['regions'] if isinstance(data, dict) and 'regions' in data else data
                ref_w = data.get('reference_width') if isinstance(data, dict) else None
                ref_h = data.get('reference_height') if isinstance(data, dict) else None
                return {'regions': regions[:2], 'ref_w': ref_w or 2550, 'ref_h': ref_h or 3300}
            return None
        except Exception as e:
            self.logger.error(f"读取增强坐标失败: {str(e)}")
            return None

    def overlay_texts_by_zip(self, target_dir: Path, results: Dict[str, dict], orders: List[Dict[str, str]]) -> int:
        cfg = self._load_enhanced_regions()
        if not cfg:
            self.logger.error("缺少 enhanced_regions.json，无法叠加写入")
            return 0
        regions = cfg['regions']
        ref_w = cfg['ref_w']
        ref_h = cfg['ref_h']
        r1 = regions[0] if len(regions) >= 1 else None
        r2 = regions[1] if len(regions) >= 2 else None
        order_map: Dict[str, Dict[str, str]] = {}
        for o in orders:
            z = self._normalize_zip_key(o.get('收件人邮编', ''))
            if z:
                order_map[z] = {'订单号': o.get('客户订单号', ''), 'SKU': o.get('sku编码（含数量）', '')}
        files = [f for f in sorted(os.listdir(target_dir)) if f.lower().endswith('.pdf')]
        applied = 0
        missing_data = 0
        applied = 0
        for fname in files:
            data = results.get(fname) or {}
            # 优先使用文件名中的邮编（若存在5位数字），否则回退到OCR结果中的邮编
            z_file = self._normalize_zip_key(Path(fname).stem)
            z_data = self._normalize_zip_key(data.get('roi3_3') or data.get('zip_code') or '')
            z = z_file or z_data
            rec = order_map.get(z)
            if not rec:
                missing_data += 1
                continue
            text1 = rec.get('订单号', '')
            text2 = rec.get('SKU', '')
            try:
                pdf_path = str(target_dir / fname)
                doc = fitz.open(pdf_path)
                page = doc.load_page(0)
                pw = page.rect.width
                ph = page.rect.height
                sx = pw / ref_w if ref_w else 1.0
                sy = ph / ref_h if ref_h else 1.0
                if r1 and not r2:
                    rect1 = fitz.Rect(r1['x1']*sx, r1['y1']*sy, r1['x2']*sx, r1['y2']*sy)
                    page.insert_textbox(rect1, f"{text1}\n{text2}".strip(), fontsize=10, color=(0,0,0), align=0)
                else:
                    if r1:
                        rect1 = fitz.Rect(r1['x1']*sx, r1['y1']*sy, r1['x2']*sx, r1['y2']*sy)
                        page.insert_textbox(rect1, text1, fontsize=10, color=(0,0,0), align=0)
                    if r2:
                        rect2 = fitz.Rect(r2['x1']*sx, r2['y1']*sy, r2['x2']*sx, r2['y2']*sy)
                        page.insert_textbox(rect2, text2, fontsize=10, color=(0,0,0), align=0)
                tmp_path = pdf_path + ".tmp.pdf"
                doc.save(tmp_path)
                doc.close()
                try:
                    os.replace(tmp_path, pdf_path)
                except Exception:
                    shutil.move(tmp_path, pdf_path)
                applied += 1
            except Exception as e:
                self.logger.error(f"叠加写入失败 {fname}: {str(e)}")
        if applied == 0 and orders:
            # 备用策略：按索引一一对应写入
            try:
                self.logger.info("按邮编未匹配到任何订单，启用按索引匹配写入")
                for i, fname in enumerate(files):
                    if i >= len(orders):
                        break
                    rec = {'订单号': orders[i].get('客户订单号', ''), 'SKU': orders[i].get('sku编码（含数量）', '')}
                    pdf_path = str(target_dir / fname)
                    doc = fitz.open(pdf_path)
                    page = doc.load_page(0)
                    pw = page.rect.width
                    ph = page.rect.height
                    sx = pw / ref_w if ref_w else 1.0
                    sy = ph / ref_h if ref_h else 1.0
                    if r1:
                        rect1 = fitz.Rect(r1['x1']*sx, r1['y1']*sy, r1['x2']*sx, r1['y2']*sy)
                        page.insert_textbox(rect1, rec.get('订单号',''), fontsize=10, color=(0,0,0), align=0)
                    if r2:
                        rect2 = fitz.Rect(r2['x1']*sx, r2['y1']*sy, r2['x2']*sx, r2['y2']*sy)
                        page.insert_textbox(rect2, rec.get('SKU',''), fontsize=10, color=(0,0,0), align=0)
                    tmp_path = pdf_path + ".tmp.pdf"
                    doc.save(tmp_path)
                    doc.close()
                    try:
                        os.replace(tmp_path, pdf_path)
                    except Exception:
                        shutil.move(tmp_path, pdf_path)
                    applied += 1
            except Exception as e:
                self.logger.error(f"索引匹配写入失败: {str(e)}")
        return applied