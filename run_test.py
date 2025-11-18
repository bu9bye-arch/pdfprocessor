import sys
from pathlib import Path
from optimized_pdf_processor import OptimizedPDFProcessor
from ocr_extractor import OCRExtractor

def main():
    root = Path(__file__).resolve().parent
    processor = OptimizedPDFProcessor()
    ocr = OCRExtractor()
    sample_folder = Path(root.parent) / '2025.11.13-pdf-v2test' / 'pdf' / '单页PDF文件夹'
    if not sample_folder.exists():
        print(f'[ERR] sample folder not found: {sample_folder}')
        sys.exit(1)
    print(f'[INFO] splitting from: {sample_folder}')
    processor.current_pdf_folder = str(sample_folder)
    split = processor.split_pdf_folder_to_single_pages(str(sample_folder))
    print(f'[INFO] split files groups: {len(split)}')
    results = processor.process_all_pages_with_ocr(ocr, None)
    print(f'[INFO] ocr results files: {len(results)}')
    # show one
    for k, v in list(results.items())[:3]:
        print(f'[SAMPLE] {k}: {v}')

if __name__ == '__main__':
    main()