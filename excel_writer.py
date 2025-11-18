import os
import logging
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

class ExcelWriter:
    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def write_to_excel(self, data_list, output_file):
        try:
            self.logger.info(f"Writing data to Excel: {output_file}")
            wb = Workbook()
            ws = wb.active
            ws.title = "提取数据"
            headers = ['区域1','区域2','区域3-1','区域3-2','区域3-3','区域4']
            for col, header in enumerate(headers, 1):
                cell = ws.cell(row=1, column=col, value=header)
                cell.font = Font(bold=True, size=12, color="FFFFFF")
                cell.fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
                cell.alignment = Alignment(horizontal="center", vertical="center")
            ws.row_dimensions[1].height = 25
            row = 2
            for data in data_list:
                r1 = data.get('roi1') or data.get('recipient_name') or ''
                r2 = data.get('roi2') or data.get('address_line1') or ''
                r31 = data.get('roi3_1') or data.get('city') or ''
                r32 = data.get('roi3_2') or data.get('state') or ''
                r33 = data.get('roi3_3') or data.get('zip_code') or ''
                r4 = data.get('roi4') or data.get('tracking_number') or ''
                ws.cell(row=row, column=1, value=r1)
                ws.cell(row=row, column=2, value=r2)
                ws.cell(row=row, column=3, value=r31)
                ws.cell(row=row, column=4, value=r32)
                ws.cell(row=row, column=5, value=r33)
                ws.cell(row=row, column=6, value=r4)
                row += 1
            for column in ws.columns:
                max_length = 0
                letter = get_column_letter(column[0].column)
                for cell in column:
                    if cell.value:
                        max_length = max(max_length, len(str(cell.value)))
                ws.column_dimensions[letter].width = min(max(max_length + 2, 10), 50)
            thin = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))
            max_row = ws.max_row
            for r in range(1, max_row+1):
                for c in range(1, 6+1):
                    ws.cell(row=r, column=c).border = thin
            for r in range(2, max_row+1):
                for c in range(1, 6+1):
                    ws.cell(row=r, column=c).alignment = Alignment(horizontal="left", vertical="center")
            summary = wb.create_sheet("汇总统计")
            summary.cell(row=1, column=1, value="PDF数据提取汇总报告")
            summary.merge_cells('A1:D1')
            t = summary.cell(row=1, column=1)
            t.font = Font(bold=True, size=16)
            t.alignment = Alignment(horizontal="center", vertical="center")
            summary.cell(row=3, column=1, value="处理时间:")
            summary.cell(row=3, column=2, value=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            summary.cell(row=4, column=1, value="总记录数:")
            summary.cell(row=4, column=2, value=len(data_list))
            successful = sum(1 for d in data_list if d.get('roi1'))
            rate = (successful/len(data_list)*100) if data_list else 0
            summary.cell(row=5, column=1, value="成功提取数:")
            summary.cell(row=5, column=2, value=successful)
            summary.cell(row=6, column=1, value="成功率:")
            summary.cell(row=6, column=2, value=f"{rate:.1f}%")
            for column in summary.columns:
                max_length = 0
                letter = get_column_letter(column[0].column)
                for cell in column:
                    if cell.value:
                        max_length = max(max_length, len(str(cell.value)))
                summary.column_dimensions[letter].width = min(max(max_length + 2, 15), 30)
            wb.save(output_file)
            self.logger.info(f"Excel file saved successfully: {output_file}")
            return True
        except Exception as e:
            self.logger.error(f"Error writing to Excel: {str(e)}")
            return False

    def write_to_csv(self, data_list, output_file):
        try:
            self.logger.info(f"Writing data to CSV: {output_file}")
            os.makedirs(os.path.dirname(output_file), exist_ok=True)
            import csv
            with open(output_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['区域1', '区域2', '区域3-1', '区域3-2', '区域3-3', '区域4'])
                for data in data_list:
                    r1 = data.get('roi1') or data.get('recipient_name') or ''
                    r2 = data.get('roi2') or data.get('address_line1') or ''
                    r31 = data.get('roi3_1') or data.get('city') or ''
                    r32 = data.get('roi3_2') or data.get('state') or ''
                    r33 = data.get('roi3_3') or data.get('zip_code') or ''
                    r4 = data.get('roi4') or data.get('tracking_number') or ''
                    writer.writerow([r1, r2, r31, r32, r33, r4])
            self.logger.info(f"CSV file saved successfully: {output_file}")
            return True
        except Exception as e:
            self.logger.error(f"Error writing to CSV: {str(e)}")
            return False