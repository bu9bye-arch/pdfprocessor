#!/usr/bin/env python3
import cv2
import numpy as np
import json
import os
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk

class EnhancedRegionSelector:
    def __init__(self, master=None):
        self.master = master
        self.window = None
        self.image_path = None
        self.original_image = None
        self.display_image = None
        self.tk_image = None
        self.regions = []
        self.current_region = None
        self.selecting = False
        self.start_x = 0
        self.start_y = 0
        self.scale_factor = 1.0
        self.base_scale = 1.0
        self.zoom_factor = 1.0
        self.min_zoom = 0.5
        self.max_zoom = 4.0
        self.max_width = 800
        self.max_height = 600
        self.status_var = None
        self.mode = 'v2'
        self.max_regions_v1 = 4
        self.max_regions_v2 = 2

    def load_image(self, image_path):
        try:
            self.image_path = image_path
            def imread_unicode(path, flags=cv2.IMREAD_COLOR):
                try:
                    return cv2.imdecode(np.fromfile(path, dtype=np.uint8), flags)
                except Exception:
                    return cv2.imread(path, flags)
            self.original_image = imread_unicode(image_path)
            if self.original_image is None:
                raise ValueError(f"无法加载图像: {image_path}")
            self.original_image = cv2.cvtColor(self.original_image, cv2.COLOR_BGR2RGB)
            height, width = self.original_image.shape[:2]
            self.base_scale = min(self.max_width / width, self.max_height / height)
            self.scale_factor = self.base_scale * self.zoom_factor
            new_width = int(width * self.scale_factor)
            new_height = int(height * self.scale_factor)
            self.display_image = cv2.resize(self.original_image, (new_width, new_height))
            return True
        except Exception:
            return False

    def create_gui(self):
        if self.master is not None:
            self.window = tk.Toplevel(self.master)
        else:
            self.window = tk.Tk()
        self.window.title("增强区域选择器 - PDF数据提取工具")
        self.window.geometry("1000x700")
        main_frame = ttk.Frame(self.window, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        header = "选择叠加写入区域" if (self.mode or 'v2') == 'v2' else "选择OCR识别区域"
        ttk.Label(main_frame, text=header, font=("Arial", 14, "bold")).grid(row=0, column=0, columnspan=3, pady=10)
        self.canvas_frame = ttk.Frame(main_frame, relief="sunken", borderwidth=2)
        self.canvas_frame.grid(row=1, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), padx=5, pady=5)
        self.canvas = tk.Canvas(self.canvas_frame, width=self.max_width, height=self.max_height, bg='white', cursor="crosshair")
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", self.on_resize)
        self.canvas.bind("<Button-1>", self.on_mouse_down)
        self.canvas.bind("<B1-Motion>", self.on_mouse_move)
        self.canvas.bind("<ButtonRelease-1>", self.on_mouse_up)
        if hasattr(self, 'on_mouse_wheel'):
            self.canvas.bind("<MouseWheel>", self.on_mouse_wheel)
        if hasattr(self, 'on_pan_start'):
            self.canvas.bind("<ButtonPress-2>", self.on_pan_start)
            self.canvas.bind("<ButtonPress-3>", self.on_pan_start)
        if hasattr(self, 'on_pan_move'):
            self.canvas.bind("<B2-Motion>", self.on_pan_move)
            self.canvas.bind("<B3-Motion>", self.on_pan_move)
        self.status_var = tk.StringVar(master=self.window)
        self.status_var.set("就绪 - 点击并拖拽选择区域")
        status_bar = ttk.Label(main_frame, textvariable=self.status_var, relief=tk.SUNKEN)
        status_bar.grid(row=3, column=0, columnspan=4, sticky=(tk.W, tk.E), pady=5)
        control_frame = ttk.Frame(main_frame)
        control_frame.grid(row=2, column=0, columnspan=3, pady=10)
        ttk.Button(control_frame, text="添加区域", command=self.add_region).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="删除选中", command=self.delete_selected_region).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="清除全部", command=self.clear_all_regions).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="保存配置", command=self.save_configuration).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="取消", command=self.cancel_selection).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="放大", command=self.zoom_in).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="缩小", command=self.zoom_out).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="适配窗口", command=self.reset_zoom).pack(side=tk.LEFT, padx=5)

        list_frame = ttk.Frame(main_frame)
        list_frame.grid(row=1, column=3, sticky=(tk.W, tk.E, tk.N, tk.S), padx=5, pady=5)
        ttk.Label(list_frame, text="已选择区域:").pack(anchor=tk.W)
        self.region_listbox = tk.Listbox(list_frame, width=30, height=15)
        self.region_listbox.pack(fill=tk.BOTH, expand=True)
        self.region_listbox.bind('<<ListboxSelect>>', self.on_region_select)

        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(1, weight=1)
        self.display_image_on_canvas()

    def display_image_on_canvas(self):
        if self.display_image is not None:
            pil_image = Image.fromarray(self.display_image)
            self.tk_image = ImageTk.PhotoImage(pil_image, master=self.window)
            self.canvas.delete("all")
            self.canvas.create_image(0, 0, anchor=tk.NW, image=self.tk_image)
            self.canvas.config(scrollregion=(0, 0, self.display_image.shape[1], self.display_image.shape[0]))
            self._set_status(f"图像已加载 - 尺寸: {self.display_image.shape[1]}x{self.display_image.shape[0]} (已缩放)")

    def scale_coordinates(self, x, y):
        orig_x = int(x / self.scale_factor)
        orig_y = int(y / self.scale_factor)
        return orig_x, orig_y

    def zoom_in(self):
        try:
            self.zoom_factor = min(self.zoom_factor * 1.2, self.max_zoom)
            height, width = self.original_image.shape[:2]
            self.scale_factor = self.base_scale * self.zoom_factor
            new_width = int(width * self.scale_factor)
            new_height = int(height * self.scale_factor)
            self.display_image = cv2.resize(self.original_image, (new_width, new_height))
            self.display_image_on_canvas()
        except Exception:
            pass

    def zoom_out(self):
        try:
            self.zoom_factor = max(self.zoom_factor / 1.2, self.min_zoom)
            height, width = self.original_image.shape[:2]
            self.scale_factor = self.base_scale * self.zoom_factor
            new_width = int(width * self.scale_factor)
            new_height = int(height * self.scale_factor)
            self.display_image = cv2.resize(self.original_image, (new_width, new_height))
            self.display_image_on_canvas()
        except Exception:
            pass

    def reset_zoom(self):
        try:
            self.zoom_factor = 1.0
            height, width = self.original_image.shape[:2]
            self.scale_factor = self.base_scale * self.zoom_factor
            new_width = int(width * self.scale_factor)
            new_height = int(height * self.scale_factor)
            self.display_image = cv2.resize(self.original_image, (new_width, new_height))
            self.display_image_on_canvas()
        except Exception:
            pass

    def on_mouse_wheel(self, event):
        try:
            if event.delta > 0:
                self.zoom_in()
            else:
                self.zoom_out()
        except Exception:
            pass

    def on_resize(self, event):
        try:
            if event.width > 0 and event.height > 0 and self.original_image is not None:
                self.max_width = event.width
                self.max_height = event.height
                height, width = self.original_image.shape[:2]
                self.base_scale = min(self.max_width / width, self.max_height / height)
                self.scale_factor = self.base_scale * self.zoom_factor
                new_width = int(width * self.scale_factor)
                new_height = int(height * self.scale_factor)
                self.display_image = cv2.resize(self.original_image, (new_width, new_height))
                self.display_image_on_canvas()
                self.redraw_all_regions()
        except Exception:
            pass

    def on_mouse_down(self, event):
        self.selecting = True
        self.start_x = int(self.canvas.canvasx(event.x))
        self.start_y = int(self.canvas.canvasy(event.y))
        orig_x, orig_y = self.scale_coordinates(self.start_x, self.start_y)
        self.current_region = {
            'display_x1': self.start_x, 'display_y1': self.start_y,
            'orig_x1': orig_x, 'orig_y1': orig_y
        }
        self._set_status(f"选择中... 起始: ({orig_x}, {orig_y})")

    def on_mouse_move(self, event):
        if self.selecting and self.current_region:
            self.canvas.delete("selection_rect")
            dx = int(self.canvas.canvasx(event.x))
            dy = int(self.canvas.canvasy(event.y))
            self.canvas.create_rectangle(
                self.current_region['display_x1'], self.current_region['display_y1'],
                dx, dy, outline="red", width=2, tags="selection_rect"
            )
            orig_x, orig_y = self.scale_coordinates(dx, dy)
            width = abs(orig_x - self.current_region['orig_x1'])
            height = abs(orig_y - self.current_region['orig_y1'])
            self._set_status(f"选择中... 当前: ({orig_x}, {orig_y}) 尺寸: {width}x{height}")

    def on_mouse_up(self, event):
        if self.selecting and self.current_region:
            dx = int(self.canvas.canvasx(event.x))
            dy = int(self.canvas.canvasy(event.y))
            orig_x, orig_y = self.scale_coordinates(dx, dy)
            self.current_region['display_x2'] = dx
            self.current_region['display_y2'] = dy
            self.current_region['orig_x2'] = orig_x
            self.current_region['orig_y2'] = orig_y
            x1, x2 = sorted([self.current_region['orig_x1'], self.current_region['orig_x2']])
            y1, y2 = sorted([self.current_region['orig_y1'], self.current_region['orig_y2']])
            width = x2 - x1
            height = y2 - y1
            if width > 10 and height > 10:
                self.current_region.update({
                    'x1': x1, 'y1': y1, 'x2': x2, 'y2': y2,
                    'width': width, 'height': height,
                    'center_x': (x1 + x2) // 2,
                    'center_y': (y1 + y2) // 2
                })
                self._set_status(f"区域选择完成 - 位置: ({x1}, {y1}) 尺寸: {width}x{height}")
            else:
                self._set_status("区域太小，请选择更大的区域")
                self.canvas.delete("selection_rect")
                self.current_region = None
            self.selecting = False

    def add_region(self):
        if self.current_region and 'x1' in self.current_region:
            limit = self.max_regions_v2 if (self.mode or 'v2') == 'v2' else self.max_regions_v1
            if len(self.regions) >= limit:
                self._set_status(f"最多只能添加{limit}个区域")
                self.canvas.delete("selection_rect")
                self.current_region = None
                return
            names_v1 = ['区域1', '区域2', '区域3', '区域4']
            names_v2 = ['订单号位置', 'SKU位置']
            names = names_v2 if (self.mode or 'v2') == 'v2' else names_v1
            name = names[len(self.regions)] if len(self.regions) < len(names) else f"自定义区域{len(self.regions) + 1}"
            region = {
                'name': name,
                'x1': self.current_region['x1'], 'y1': self.current_region['y1'],
                'x2': self.current_region['x2'], 'y2': self.current_region['y2'],
                'width': self.current_region['width'], 'height': self.current_region['height'],
                'center_x': self.current_region['center_x'], 'center_y': self.current_region['center_y']
            }
            self.regions.append(region)
            dx1 = int(region['x1'] * self.scale_factor)
            dy1 = int(region['y1'] * self.scale_factor)
            dx2 = int(region['x2'] * self.scale_factor)
            dy2 = int(region['y2'] * self.scale_factor)
            self.canvas.create_rectangle(dx1, dy1, dx2, dy2, outline="green", width=2, tags=f"region_{len(self.regions)}")
            self.canvas.create_text(dx1 + 5, dy1 - 5, text=f"{len(self.regions)}. {region['name']}", anchor=tk.W, fill="green", font=("Arial", 10, "bold"), tags=f"label_{len(self.regions)}")
            self.update_region_list()
            self.canvas.delete("selection_rect")
            self.current_region = None
            self._set_status(f"已添加区域: {region['name']} (共{len(self.regions)}个)")
        else:
            self._set_status("请先选择一个区域")

    def on_pan_start(self, event):
        try:
            self.canvas.scan_mark(event.x, event.y)
        except Exception:
            pass

    def on_pan_move(self, event):
        try:
            self.canvas.scan_dragto(event.x, event.y, gain=1)
        except Exception:
            pass

    def delete_selected_region(self):
        selection = getattr(self, 'region_listbox', None).curselection() if hasattr(self, 'region_listbox') else []
        if selection:
            index = selection[0]
            if 0 <= index < len(self.regions):
                deleted_region = self.regions.pop(index)
                self.canvas.delete(f"region_{index + 1}")
                self.canvas.delete(f"label_{index + 1}")
                self.redraw_all_regions()
                self.update_region_list()
                self._set_status(f"已删除区域: {deleted_region['name']}")

    def clear_all_regions(self):
        if self.regions:
            result = messagebox.askyesno("确认", f"确定要清除所有 {len(self.regions)} 个区域吗？")
            if result:
                self.regions = []
                self.canvas.delete("all")
                self.display_image_on_canvas()
                self.update_region_list()
                self._set_status("已清除所有区域")

    def redraw_all_regions(self):
        for i in range(len(self.regions) + 1):
            self.canvas.delete(f"region_{i + 1}")
            self.canvas.delete(f"label_{i + 1}")
        for i, region in enumerate(self.regions):
            dx1 = int(region['x1'] * self.scale_factor)
            dy1 = int(region['y1'] * self.scale_factor)
            dx2 = int(region['x2'] * self.scale_factor)
            dy2 = int(region['y2'] * self.scale_factor)
            self.canvas.create_rectangle(dx1, dy1, dx2, dy2, outline="green", width=2, tags=f"region_{i + 1}")
            self.canvas.create_text(dx1 + 5, dy1 - 5, text=f"{i + 1}. {region['name']}", anchor=tk.W, fill="green", font=("Arial", 10, "bold"), tags=f"label_{i + 1}")

    def update_region_list(self):
        if hasattr(self, 'region_listbox'):
            self.region_listbox.delete(0, tk.END)
            for i, region in enumerate(self.regions):
                display_text = f"{i + 1}. {region['name']}"
                display_text += f" ({region['x1']},{region['y1']})-{region['width']}×{region['height']}"
                self.region_listbox.insert(tk.END, display_text)

    def on_region_select(self, event):
        selection = getattr(self, 'region_listbox', None).curselection() if hasattr(self, 'region_listbox') else []
        if selection:
            index = selection[0]
            if 0 <= index < len(self.regions):
                region = self.regions[index]
                self._set_status(f"选中: {region['name']} - 位置: ({region['x1']}, {region['y1']})")

    def save_configuration(self):
        if not self.regions:
            messagebox.showwarning("警告", "没有选择任何区域")
            return
        self._save_json_configs()
        messagebox.showinfo("成功", f"配置已保存！共保存了 {len(self.regions)} 个区域")
        self.window.destroy()

    def cancel_selection(self):
        if self.regions:
            result = messagebox.askyesno("确认", "确定要取消吗？未保存的选择将丢失。")
            if not result:
                return
        self.regions = []
        self.window.destroy()

    def run_selection(self, image_path, mode='v2'):
        if not self.load_image(image_path):
            return None
        self.mode = mode or 'v2'
        self.regions = []
        self.current_region = None
        self.create_gui()
        if self.master is not None:
            self.window.grab_set()
            self.window.wait_window()
        else:
            self.window.mainloop()
        if not self.regions and self.current_region and 'x1' in self.current_region:
            self.regions.append({
                'name': '区域1',
                'x1': self.current_region['x1'], 'y1': self.current_region['y1'],
                'x2': self.current_region['x2'], 'y2': self.current_region['y2'],
                'width': self.current_region['width'], 'height': self.current_region['height'],
                'center_x': self.current_region['center_x'], 'center_y': self.current_region['center_y']
            })
        self._save_json_configs()
        return self.regions

    def _set_status(self, text: str):
        try:
            if self.status_var is not None:
                self.status_var.set(text)
        except Exception:
            pass

    def _save_json_configs(self):
        if not self.regions:
            return
        if (self.mode or 'v2') == 'v2':
            json_config = {
                'regions': self.regions,
                'image_path': self.image_path,
                'scale_factor': self.scale_factor,
                'max_dimensions': {'width': self.max_width, 'height': self.max_height},
                'image_dimensions': {'width': int(self.original_image.shape[1]), 'height': int(self.original_image.shape[0])},
                'reference_width': int(self.original_image.shape[1]),
                'reference_height': int(self.original_image.shape[0])
            }
            with open('enhanced_regions.json', 'w', encoding='utf-8') as f:
                json.dump(json_config, f, ensure_ascii=False, indent=2)
        else:
            to_save = []
            for r in self.regions:
                to_save.append({'x1': int(r['x1']), 'y1': int(r['y1']), 'x2': int(r['x2']), 'y2': int(r['y2'])})
            ref_h, ref_w = self.original_image.shape[:2]
            with open('selected_regions.json', 'w', encoding='utf-8') as f:
                json.dump({'regions': to_save, 'reference_width': int(ref_w), 'reference_height': int(ref_h)}, f, ensure_ascii=False, indent=2)