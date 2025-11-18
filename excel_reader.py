import logging
from pathlib import Path
from typing import List, Dict
from openpyxl import load_workbook


class ExcelReader:
    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def read_orders(self, xlsx_path: str) -> List[Dict[str, str]]:
        path = Path(xlsx_path)
        wb = load_workbook(path, data_only=True)
        ws = wb.active
        header_row_idx = None
        candidate_headers = []
        for r in range(1, 10 + 1):
            row_vals = [str(c.value).strip() if c.value is not None else '' for c in ws[r]]
            candidate_headers.append(row_vals)
        headers = []
        required = [
            '日期', '客户订单号', 'sku编码（含数量）', '仓库发货地址+姓名', '商品重量（g）',
            '收件人姓', '收件人名', '收件人详细具体地址（含附加信息如apt）',
            '收件人城市', '收件人州（简写）', '收件人邮编', '备注'
        ]
        for row_vals in candidate_headers:
            if row_vals and sum(h in row_vals for h in required) >= max(6, len(required)//2):
                headers = row_vals
                header_row_idx = candidate_headers.index(row_vals) + 1
                break
        missing = [h for h in required if h not in headers]
        if missing:
            raise ValueError(f"Excel缺少表头: {', '.join(missing)}")
        index = {h: headers.index(h) for h in required if h in headers}
        records: List[Dict[str, str]] = []
        start_row = (header_row_idx or 1) + 1
        for row in ws.iter_rows(min_row=start_row, values_only=True):
            def val(h):
                idx = index.get(h)
                v = row[idx] if (idx is not None and idx < len(row)) else ''
                return str(v).strip() if v is not None else ''
            records.append({
                '客户订单号': val('客户订单号'),
                'sku编码（含数量）': val('sku编码（含数量）'),
                '收件人邮编': val('收件人邮编')
            })
        return records

    def read_region33(self, xlsx_path: Path) -> List[str]:
        wb = load_workbook(xlsx_path, data_only=True)
        ws = wb.active
        headers = [str(c.value).strip() if c.value is not None else '' for c in ws[1]]
        if '区域3-3' not in headers:
            raise ValueError('汇总表缺少列: 区域3-3')
        idx = headers.index('区域3-3')
        keys: List[str] = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            v = row[idx] if idx < len(row) else ''
            s = str(v).strip() if v is not None else ''
            keys.append(s)
        return keys