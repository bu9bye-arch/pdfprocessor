import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import os
import sys
from datetime import datetime
from pathlib import Path
import logging

from optimized_pdf_processor import OptimizedPDFProcessor
from ocr_extractor import OCRExtractor
from excel_writer import ExcelWriter
from enhanced_region_selector import EnhancedRegionSelector
from excel_reader import ExcelReader


class IntegratedPDFApp:
    def __init__(self, root):
        self.root = root
        self.root.title("PDF数据提取与写入工具 (v1+v2)")
        self.root.geometry("900x700")
        self.root.minsize(800, 600)

        self.pdf_processor = OptimizedPDFProcessor()
        self.ocr_extractor = OCRExtractor()
        self.excel_writer = ExcelWriter()
        self.region_selector = EnhancedRegionSelector(self.root)
        self.excel_reader = ExcelReader()

        self.is_processing = False
        self.processing_thread = None
        self.current_pdf_folder = None
        self.default_v1_coords = Path('selected_regions.json')
        self.default_v2_coords = Path('enhanced_regions.json')

        self.source_var = tk.StringVar()
        self.xlsx_var = tk.StringVar()
        self.coord_v1_status_var = tk.StringVar(value="v1坐标: 未检测")
        self.coord_v2_status_var = tk.StringVar(value="v2坐标: 未检测")
        self.status_var = tk.StringVar(value="就绪 - 请选择PDF文件夹与目标表")
        self.progress_var = tk.DoubleVar(value=0.0)
        self.use_default_coords_var = tk.BooleanVar(value=True)

        self.setup_logging()
        self.create_gui()
        self.check_coordinates_status()

    def setup_logging(self):
        log_dir = Path("./pdf/日志文件夹")
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = log_dir / f"pdf_processor_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s - %(levelname)s - %(message)s",
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)

    def create_gui(self):
        main_frame = ttk.Frame(self.root, padding="16 14 16 14")
        main_frame.grid(row=0, column=0, sticky="nsew")
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        ttk.Label(main_frame, text="PDF批量数据提取与写入工具", font=("Arial", 18, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        ttk.Label(main_frame, textvariable=self.coord_v1_status_var, font=("Arial", 10, "italic")).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(0, 6)
        )
        ttk.Label(main_frame, textvariable=self.coord_v2_status_var, font=("Arial", 10, "italic")).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(0, 12)
        )

        source_frame = ttk.LabelFrame(main_frame, text="目标PDF文件夹", padding="10")
        source_frame.grid(row=3, column=0, columnspan=2, sticky="ew")
        source_frame.columnconfigure(0, weight=1)

        ttk.Entry(source_frame, textvariable=self.source_var).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(source_frame, text="浏览", command=self.select_pdf_folder).grid(row=0, column=1)

        ttk.Checkbutton(
            source_frame,
            text="是否启用默认配置（否则将弹出区域选择）",
            variable=self.use_default_coords_var,
            command=self.on_toggle_default_coords
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(8, 0))

        xlsx_frame = ttk.LabelFrame(main_frame, text="目标表格(xlsx)", padding="10")
        xlsx_frame.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        xlsx_frame.columnconfigure(0, weight=1)
        ttk.Entry(xlsx_frame, textvariable=self.xlsx_var).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(xlsx_frame, text="选择文件", command=self.select_xlsx_file).grid(row=0, column=1)

        progress_frame = ttk.LabelFrame(main_frame, text="处理进度", padding="10")
        progress_frame.grid(row=5, column=0, columnspan=2, sticky="ew", pady=8)
        progress_frame.columnconfigure(0, weight=1)

        self.progress_bar = ttk.Progressbar(progress_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.grid(row=0, column=0, sticky="ew")
        ttk.Label(progress_frame, textvariable=self.status_var).grid(row=1, column=0, sticky="w", pady=(6, 0))

        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=6, column=0, columnspan=2, sticky="ew", pady=10)
        for i in range(4):
            button_frame.columnconfigure(i, weight=1)

        self.start_button = ttk.Button(button_frame, text="开始处理", command=self.start_processing, state=tk.DISABLED)
        self.start_button.grid(row=0, column=0, padx=5, sticky="ew")
        ttk.Button(button_frame, text="打开输出目录", command=self.open_output_dir).grid(row=0, column=1, padx=5, sticky="ew")
        ttk.Button(button_frame, text="清空日志", command=self.clear_log).grid(row=0, column=2, padx=5, sticky="ew")
        ttk.Button(button_frame, text="退出", command=self.on_closing).grid(row=0, column=3, padx=5, sticky="ew")

        log_frame = ttk.LabelFrame(main_frame, text="运行日志", padding="10")
        log_frame.grid(row=7, column=0, columnspan=2, sticky="nsew")
        main_frame.rowconfigure(7, weight=1)
        log_frame.rowconfigure(0, weight=1)
        log_frame.columnconfigure(0, weight=1)

        self.log_text = scrolledtext.ScrolledText(log_frame, height=14, wrap="word")
        self.log_text.grid(row=0, column=0, sticky="nsew")

        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def check_coordinates_status(self):
        v1_ok = self.default_v1_coords.exists()
        v2_ok = self.default_v2_coords.exists()
        self.coord_v1_status_var.set(f"v1坐标: {'✅ 已检测到 selected_regions.json' if v1_ok else '⚠️ 未找到'}")
        self.coord_v2_status_var.set(f"v2坐标: {'✅ 已检测到 enhanced_regions.json' if v2_ok else '⚠️ 未找到'}")
        self.update_start_button_state()

    def on_toggle_default_coords(self):
        if self.use_default_coords_var.get() and not self.default_v1_coords.exists():
            messagebox.showwarning("提示", "未找到默认坐标文件，仍需完成区域选择。")
        self.check_coordinates_status()

    def select_pdf_folder(self):
        folder_path = filedialog.askdirectory(title="选择包含PDF文件的文件夹")
        if folder_path:
            self.source_var.set(folder_path)
            self.current_pdf_folder = folder_path
            self.log_message(f"已选择PDF文件夹: {os.path.basename(folder_path)}")
            self.update_start_button_state()

    def select_xlsx_file(self):
        file_path = filedialog.askopenfilename(title="选择xlsx文件", filetypes=[("Excel文件","*.xlsx")])
        if file_path:
            self.xlsx_var.set(file_path)
            self.log_message(f"已选择Excel文件: {os.path.basename(file_path)}")

    def update_start_button_state(self):
        has_folder = bool(self.source_var.get().strip())
        has_xlsx = bool(self.xlsx_var.get().strip())
        state = tk.NORMAL if has_folder and has_xlsx and not self.is_processing else tk.DISABLED
        self.start_button.config(state=state)

    def log_message(self, message: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        def append():
            self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
            self.log_text.see(tk.END)
        self.root.after(0, append)
        self.logger.info(message)

    def clear_log(self):
        self.log_text.delete(1.0, tk.END)

    def open_output_dir(self):
        output_dir = Path("./pdf/表格输出文件夹")
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
            target_path = output_dir.resolve()
            if os.name == 'nt':
                os.startfile(str(target_path))
            else:
                import subprocess
                opener = 'open' if sys.platform == 'darwin' else 'xdg-open'
                subprocess.Popen([opener, str(target_path)])
        except Exception as exc:
            messagebox.showerror("错误", f"无法打开输出目录: {exc}")

    def set_status(self, text: str):
        self.root.after(0, lambda: self.status_var.set(text))

    def update_progress(self, value: float):
        self.root.after(0, lambda: self.progress_var.set(value))

    def start_processing(self):
        if self.is_processing:
            messagebox.showinfo("提示", "处理已在进行中")
            return
        folder = self.source_var.get().strip()
        if not folder:
            messagebox.showerror("错误", "请先选择PDF文件夹")
            return
        if not Path(folder).exists():
            messagebox.showerror("错误", "PDF文件夹不存在")
            return
        xlsx_path = self.xlsx_var.get().strip()
        if not xlsx_path:
            messagebox.showerror("错误", "请先选择xlsx文件")
            return
        if not Path(xlsx_path).exists():
            messagebox.showerror("错误", "xlsx文件不存在")
            return

        self.current_pdf_folder = folder
        self.is_processing = True
        self.progress_var.set(0)
        self.set_status("正在准备处理...")
        self.start_button.config(state=tk.DISABLED)
        self.log_message("=" * 60)
        self.log_message("开始整包处理流程")
        self.log_message("=" * 60)

        self.processing_thread = threading.Thread(target=self._run_processing_pipeline, args=(xlsx_path,), daemon=True)
        self.processing_thread.start()

    def _run_processing_pipeline(self, xlsx_path: str):
        try:
            if not self._split_pdfs():
                return

            if not self.ocr_extractor.ocr_available:
                self.log_message("❌ OCR不可用：未检测到可用的Tesseract，请在final目录或系统中安装/配置")
                self.set_status("OCR不可用，流程终止")
                return

            if not self.use_default_coords_var.get():
                image_path = self._get_first_page_image()
                if not image_path:
                    self.log_message("❌ 无法生成区域选择图像")
                    return
                self.log_message("🔍 等待区域选择...")
                if not self._perform_region_selection_sync(image_path, 'v1'):
                    self.log_message("⚠️ v1区域选择被取消，流程终止")
                    return
                self.log_message("✅ v1区域选择完成")
                self.log_message("🔍 进行v2坐标选择（叠加写入区域）...")
                if not self._perform_region_selection_sync(image_path, 'v2'):
                    self.log_message("⚠️ v2区域选择被取消，流程终止")
                    return
                self.log_message("✅ v2区域选择完成")

            results = self._run_batch_ocr()
            if results is None:
                return

            self.set_status("复制单页到处理目录并重命名...")
            copied = self.pdf_processor.copy_single_pages_to_processed()
            self.log_message(f"📂 已复制 {copied} 个PDF到处理目录")
            try:
                folder_name = os.path.basename(self.current_pdf_folder)
                merged_filename = f"{folder_name}_汇总数据.xlsx"
                merged_output_path = os.path.join(self.pdf_processor.output_excel_dir, merged_filename)
                renamed = self.pdf_processor.rename_pages_by_region33_prefix_from_excel(merged_output_path)
                self.log_message(f"📛 已根据区域3-3前缀重命名 {renamed} 个PDF")
            except Exception as exc:
                self.log_message(f"⚠️ 重命名步骤失败: {exc}")

            if not self._run_v2_overlay(xlsx_path, results):
                return

            self.log_message("🎉 全部处理流程完成")
        except Exception as exc:
            self.log_message(f"❌ 处理流程失败: {exc}")
        finally:
            self._cleanup_after_run()

    def _split_pdfs(self) -> bool:
        self.set_status("正在拆分PDF文件...")
        all_split_files = self.pdf_processor.split_pdf_folder_to_single_pages(self.current_pdf_folder)
        if not all_split_files:
            self.log_message("❌ PDF批量拆分失败")
            self.set_status("PDF拆分失败")
            return False
        total_pages = sum(len(pages) for pages in all_split_files.values())
        self.log_message(f"✅ PDF拆分完成，共生成 {total_pages} 个单页")
        self.set_status("PDF拆分完成")
        return True

    def _get_first_page_image(self) -> str:
        single_pages_dir = Path("./pdf/单页PDF文件夹")
        pdf_files = sorted(f for f in single_pages_dir.iterdir() if f.suffix.lower() == '.pdf')
        if not pdf_files:
            return ""
        return self.pdf_processor.convert_first_page_to_image(str(pdf_files[0]))

    def _perform_region_selection_sync(self, image_path: str, mode: str) -> bool:
        done_event = threading.Event()
        result_holder = {}

        def launch_selector():
            try:
                res = self.region_selector.run_selection(image_path, mode)
                result_holder['result'] = res
            finally:
                done_event.set()

        self.root.after(0, launch_selector)
        done_event.wait()
        success = bool(result_holder.get('result'))
        if success:
            self.check_coordinates_status()
        return success

    def _run_batch_ocr(self):
        self.set_status("正在执行批量OCR...")

        def progress_callback(progress, message):
            self.update_progress(progress)
            self.set_status(f"{message}")
            self.log_message(f"进度 {progress:.1f}% - {message}")

        results = self.pdf_processor.process_all_pages_with_ocr(self.ocr_extractor, progress_callback)
        if not results:
            self.log_message("⚠️ 批量OCR未返回有效结果")
            self.set_status("批量OCR失败")
            return None
        # 检查是否全部为空，给出提示但继续后续流程
        non_empty = any(any((v or '').strip() for v in d.values()) for d in results.values())
        if not non_empty:
            self.log_message("⚠️ OCR结果为空，请检查坐标配置或Tesseract安装")

        self.log_message(f"✅ 批量OCR完成，成功处理 {len(results)} 个文件")
        self.pdf_processor.current_pdf_folder = self.current_pdf_folder
        success = self.pdf_processor.save_results_to_excel(results, self.excel_writer)

        if success:
            self.set_status("汇总表已生成")
            self.log_message("📊 Excel汇总文件已生成")
        else:
            self.set_status("汇总表生成失败")
            self.log_message("⚠️ Excel汇总文件生成失败")
            return None

        try:
            self.pdf_processor.save_results_to_csv(results, self.excel_writer)
            self.log_message("📝 CSV数据已保存到日志目录")
        except Exception as exc:
            self.log_message(f"⚠️ CSV保存失败: {exc}")

        renamed_count, updated_results = self.pdf_processor.rename_single_pages_and_update_results(results)
        self.log_message(f"📄 已根据表格第一列或追踪号重命名 {renamed_count} 个PDF文件")
        return updated_results

    def _run_v2_overlay(self, xlsx_path: str, results: dict) -> bool:
        try:
            self.set_status("读取目标表数据...")
            orders = self.excel_reader.read_orders(xlsx_path)
            self.log_message(f"✅ 读取目标表记录 {len(orders)} 条")

            self.set_status("叠加订单与SKU到PDF...")
            applied = self.pdf_processor.overlay_texts_by_zip(Path(self.pdf_processor.processed_pages_dir), results, orders)
            self.log_message(f"✍️ 已叠加写入 {applied} 个PDF文件")
            return True
        except Exception as exc:
            self.log_message(f"❌ 写入步骤失败: {exc}")
            return False

    def _cleanup_after_run(self):
        self.is_processing = False
        self.update_progress(0)
        self.set_status("就绪 - 请选择PDF文件夹与目标表")
        self.root.after(0, self.update_start_button_state)
        try:
            self.pdf_processor.cleanup_temp_files()
            self.log_message("🧹 已清理pdf目录下的临时图片文件")
        except Exception as exc:
            self.log_message(f"⚠️ 临时文件清理失败: {exc}")

    def on_closing(self):
        if self.is_processing:
            if not messagebox.askokcancel("确认", "处理正在进行中，确定要退出吗?"):
                return
        self.root.destroy()
        os._exit(0)


if __name__ == "__main__":
    root = tk.Tk()
    app = IntegratedPDFApp(root)
    root.mainloop()