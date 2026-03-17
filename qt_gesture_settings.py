from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from gesture_config import GestureConfig
from utils import log
import json

class QtGestureSettingsDialog(QDialog):
    """Qt 版本的手勢設定對話框"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.config = GestureConfig()
        self.current_editing_gesture = None
        self.finger_checkboxes = []
        
        
        self.init_ui()
        
    def init_ui(self):
        """初始化使用者界面"""
        self.setWindowTitle("手勢控制系統 - 設定")
        self.setGeometry(200, 200, 1200, 800)
        self.setModal(True)
        
        main_layout = QHBoxLayout()
        
        # 左側：手勢列表和分類
        left_widget = self.create_left_panel()
        main_layout.addWidget(left_widget, 1)
        
        # 右側：手勢編輯
        right_widget = self.create_right_panel()
        main_layout.addWidget(right_widget, 2)
        
        self.setLayout(main_layout)
        self.load_gesture_list()
        
        # 應用樣式
        self.apply_dark_theme()
        
    def create_left_panel(self):
        """創建左側面板"""
        left_widget = QWidget()
        left_layout = QVBoxLayout()
        
        # 標題
        title_label = QLabel("手勢列表")
        title_label.setFont(QFont("Arial", 14, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        left_layout.addWidget(title_label)
        
        # 分類標籤
        category_layout = QHBoxLayout()
        self.category_buttons = {}
        categories = ["全部", "計時器", "滑鼠控制", "媒體控制", "系統"]
        
        for category in categories:
            btn = QPushButton(category)
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, cat=category: self.filter_gestures(cat))
            self.category_buttons[category] = btn
            category_layout.addWidget(btn)
        
        self.category_buttons["全部"].setChecked(True)
        left_layout.addLayout(category_layout)
        
        # 手勢列表
        self.gesture_list = QListWidget()
        self.gesture_list.itemClicked.connect(self.on_gesture_select)
        left_layout.addWidget(self.gesture_list)
        
        # 搜尋框
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("搜尋:"))
        self.search_box = QLineEdit()
        self.search_box.textChanged.connect(self.filter_gestures_by_text)
        search_layout.addWidget(self.search_box)
        left_layout.addLayout(search_layout)
        
        left_widget.setLayout(left_layout)
        return left_widget
        
    def create_right_panel(self):
        """創建右側面板"""
        right_widget = QWidget()
        right_layout = QVBoxLayout()
        
        # 當前選擇的手勢
        self.current_gesture_label = QLabel("請選擇一個手勢進行編輯")
        self.current_gesture_label.setFont(QFont("Arial", 12, QFont.Bold))
        self.current_gesture_label.setAlignment(Qt.AlignCenter)
        right_layout.addWidget(self.current_gesture_label)
        
        # 手勢描述
        self.gesture_description = QLabel("")
        self.gesture_description.setWordWrap(True)
        self.gesture_description.setMaximumHeight(80)
        right_layout.addWidget(self.gesture_description)
        
        # 分隔線
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        right_layout.addWidget(line)
        
        # 手指設定組
        finger_group = QGroupBox("手指狀態設定")
        finger_layout = QVBoxLayout()
        
        # 手指選擇 - 使用更直觀的佈局
        finger_grid = QGridLayout()
        finger_names = ["拇指", "食指", "中指", "無名指", "小拇指"]
        finger_icons = ["👍", "👆", "🖕", "💍", "🤙"]
        
        for i, (finger_name, icon) in enumerate(zip(finger_names, finger_icons)):
            finger_widget = QWidget()
            finger_widget_layout = QVBoxLayout()
            
            # 圖示
            icon_label = QLabel(icon)
            icon_label.setFont(QFont("Arial", 24))
            icon_label.setAlignment(Qt.AlignCenter)
            finger_widget_layout.addWidget(icon_label)
            
            # 複選框
            checkbox = QCheckBox(finger_name)
            checkbox.setFont(QFont("Arial", 10))
            checkbox.stateChanged.connect(self.update_gesture_preview)
            self.finger_checkboxes.append(checkbox)
            finger_widget_layout.addWidget(checkbox)
            
            finger_widget.setLayout(finger_widget_layout)
            finger_grid.addWidget(finger_widget, 0, i)
        
        finger_layout.addLayout(finger_grid)
        
        # 預設手勢模板
        template_layout = QVBoxLayout()
        template_layout.addWidget(QLabel("快速選擇模板:"))
        
        template_grid = QGridLayout()
        templates = {
            "握拳": [0, 0, 0, 0, 0],
            "食指": [0, 1, 0, 0, 0],
            "讚": [1, 0, 0, 0, 0],
            "勝利": [0, 1, 1, 0, 0],
            "OK": [1, 1, 0, 0, 0],
            "三指": [0, 1, 1, 1, 0],
            "四指": [0, 1, 1, 1, 1],
            "張手": [1, 1, 1, 1, 1],
            "搖滾": [0, 1, 0, 0, 1],
            "蠻牛角": [1, 1, 0, 0, 1]
        }
        
        row, col = 0, 0
        for name, pattern in templates.items():
            btn = QPushButton(name)
            btn.clicked.connect(lambda checked, p=pattern: self.apply_template(p))
            template_grid.addWidget(btn, row, col)
            col += 1
            if col >= 5:
                col = 0
                row += 1
        
        template_layout.addLayout(template_grid)
        finger_layout.addLayout(template_layout)
        finger_group.setLayout(finger_layout)
        right_layout.addWidget(finger_group)
        
        # 手勢預覽
        preview_group = QGroupBox("手勢預覽")
        preview_layout = QVBoxLayout()
        
        self.preview_label = QLabel("手勢預覽: ")
        self.preview_label.setFont(QFont("Arial", 11))
        preview_layout.addWidget(self.preview_label)
        
        self.binary_preview = QLabel("二進制: ")
        self.binary_preview.setFont(QFont("Courier", 11))
        preview_layout.addWidget(self.binary_preview)
        
        # 視覺化預覽
        self.visual_preview = QLabel("👋")
        self.visual_preview.setFont(QFont("Arial", 32))
        self.visual_preview.setAlignment(Qt.AlignCenter)
        preview_layout.addWidget(self.visual_preview)
        
        preview_group.setLayout(preview_layout)
        right_layout.addWidget(preview_group)
        
        # 測試區域
        test_group = QGroupBox("測試手勢")
        test_layout = QVBoxLayout()
        
        test_btn = QPushButton("🧪 測試當前手勢")
        test_btn.clicked.connect(self.test_gesture)
        test_layout.addWidget(test_btn)
        
        self.test_result = QLabel("")
        self.test_result.setWordWrap(True)
        self.test_result.setMaximumHeight(100)
        test_layout.addWidget(self.test_result)
        
        test_group.setLayout(test_layout)
        right_layout.addWidget(test_group)
        
        # 操作按鈕
        button_layout = QHBoxLayout()
        
        save_btn = QPushButton("💾 保存")
        save_btn.clicked.connect(self.save_current_gesture)
        button_layout.addWidget(save_btn)
        
        reset_btn = QPushButton("🔄 重置")
        reset_btn.clicked.connect(self.reset_current_gesture)
        button_layout.addWidget(reset_btn)
        
        copy_btn = QPushButton("📋 複製")
        copy_btn.clicked.connect(self.copy_gesture_config)
        button_layout.addWidget(copy_btn)
        
        right_layout.addLayout(button_layout)
        
        # 底部按鈕
        bottom_layout = QHBoxLayout()
        
        import_btn = QPushButton("📥 匯入設定")
        import_btn.clicked.connect(self.import_settings)
        bottom_layout.addWidget(import_btn)
        
        export_btn = QPushButton("📤 匯出設定")
        export_btn.clicked.connect(self.export_settings)
        bottom_layout.addWidget(export_btn)
        
        reset_all_btn = QPushButton("⚠️ 全部重置")
        reset_all_btn.clicked.connect(self.reset_all_gestures)
        bottom_layout.addWidget(reset_all_btn)
        
        close_btn = QPushButton("✅ 完成")
        close_btn.clicked.connect(self.accept)
        bottom_layout.addWidget(close_btn)
        
        right_layout.addLayout(bottom_layout)
        
        right_widget.setLayout(right_layout)
        return right_widget
    
    def apply_dark_theme(self):
        """應用深色主題"""
        self.setStyleSheet("""
            QDialog {
                background-color: #2b2b2b;
                color: #ffffff;
            }
            QLabel {
                color: #ffffff;
            }
            QGroupBox {
                font-weight: bold;
                border: 2px solid #555555;
                border-radius: 5px;
                margin-top: 1ex;
                padding-top: 10px;
                color: #ffffff;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
            }
            QListWidget {
                background-color: #3c3c3c;
                border: 1px solid #555555;
                border-radius: 3px;
                color: #ffffff;
            }
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #555555;
            }
            QListWidget::item:selected {
                background-color: #4a90e2;
                color: #ffffff;
            }
            QListWidget::item:hover {
                background-color: #357abd;
            }
            QPushButton {
                background-color: #4a90e2;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
                min-height: 20px;
            }
            QPushButton:hover {
                background-color: #357abd;
            }
            QPushButton:pressed {
                background-color: #2968a3;
            }
            QPushButton:checked {
                background-color: #357abd;
                border: 2px solid #ffffff;
            }
            QLineEdit {
                background-color: #3c3c3c;
                border: 1px solid #555555;
                border-radius: 3px;
                padding: 5px;
                color: #ffffff;
            }
            QCheckBox {
                color: #ffffff;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
            }
            QCheckBox::indicator:unchecked {
                border: 2px solid #555555;
                background-color: #3c3c3c;
                border-radius: 3px;
            }
            QCheckBox::indicator:checked {
                border: 2px solid #4a90e2;
                background-color: #4a90e2;
                border-radius: 3px;
            }
        """)
    
    def load_gesture_list(self):
        """載入手勢列表"""
        self.gesture_list.clear()
        all_gestures = self.config.get_all_gestures()
        
        for gesture_name in sorted(all_gestures.keys()):
            description = self.config.get_gesture_description(gesture_name)
            gesture_pattern = all_gestures[gesture_name]
            pattern_str = ''.join(map(str, gesture_pattern))
            
            # 創建豐富的顯示項目
            item_text = f"{description}\n手勢: {pattern_str} | 代碼: {gesture_name}"
            item = QListWidgetItem(item_text)
            item.setData(Qt.UserRole, gesture_name)  # 儲存手勢名稱
            
            # 根據類別設定不同顏色
            # 根據類別設定不同顏色
            category = self.config.get_gesture_category(gesture_name)
            if category == "系統":
                item.setBackground(QColor(220, 20, 60, 80))     # 紅色 - 系統手勢
            elif "timer" in gesture_name:
                item.setBackground(QColor(70, 130, 180, 80))  # 藍色
            elif "mouse" in gesture_name:
                item.setBackground(QColor(34, 139, 34, 80))   # 綠色
            elif "media" in gesture_name:
                item.setBackground(QColor(255, 140, 0, 80))   # 橙色
            else:
                item.setBackground(QColor(128, 0, 128, 80))   # 紫色
                
            self.gesture_list.addItem(item)
    
    def filter_gestures(self, category):
        """按分類過濾手勢"""
        # 更新按鈕狀態
        for cat, btn in self.category_buttons.items():
            btn.setChecked(cat == category)
        
        # 過濾列表
        for i in range(self.gesture_list.count()):
            item = self.gesture_list.item(i)
            gesture_name = item.data(Qt.UserRole)
            
            if category == "全部":
                item.setHidden(False)
            elif category == "計時器":
                item.setHidden("timer" not in gesture_name)
            elif category == "滑鼠控制":
                item.setHidden("mouse" not in gesture_name)
            elif category == "媒體控制":
                item.setHidden("media" not in gesture_name)
            elif category == "系統":
                gesture_category = self.config.get_gesture_category(gesture_name)
                item.setHidden(gesture_category != "系統")
    
    def filter_gestures_by_text(self, text):
        """按文字搜尋過濾手勢"""
        for i in range(self.gesture_list.count()):
            item = self.gesture_list.item(i)
            item.setHidden(text.lower() not in item.text().lower())
    
    def on_gesture_select(self, item):
        """手勢選擇事件"""
        gesture_name = item.data(Qt.UserRole)
        self.current_editing_gesture = gesture_name
        self.load_gesture_settings(gesture_name)
    
    def load_gesture_settings(self, gesture_name):
        """載入指定手勢的設定"""
        gesture_fingers = self.config.get_gesture(gesture_name)
        description = self.config.get_gesture_description(gesture_name)
        
        # 更新標題和描述
        self.current_gesture_label.setText(f"編輯手勢: {description}")
        
        # 顯示詳細描述
        detail_text = f"手勢代碼: {gesture_name} | 當前設定: {gesture_fingers}\n"
        detail_text += f"說明: {self.get_gesture_help(gesture_name)}"
        self.gesture_description.setText(detail_text)
        
        # 更新複選框狀態
        for i, checkbox in enumerate(self.finger_checkboxes):
            checkbox.setChecked(bool(gesture_fingers[i]))
        
        self.update_gesture_preview()
    
    def get_gesture_help(self, gesture_name):
        """取得手勢的詳細說明"""
        help_texts = {
            "system_confirmation": "用於識別和確認操作手的手勢",
            "timer_add_1min": "伸出食指來設定1分鐘計時",
            "timer_add_2min": "伸出食指和中指來設定2分鐘計時",
            "timer_add_3min": "伸出三根手指來設定3分鐘計時",
            "timer_add_4min": "伸出四根手指來設定4分鐘計時",
            "timer_add_5min": "張開整隻手來設定5分鐘計時",
            "timer_start": "拇指加食指的手勢來開始或繼續計時",
            "timer_pause": "握拳的手勢來暫停計時",
            "timer_reset": "只伸出中指來重置計時器",
            "mouse_move": "只伸出食指來控制滑鼠移動",
            "mouse_left_click": "拇指加食指來執行左鍵點擊",
            "mouse_right_click": "食指加中指來執行右鍵點擊",
            "mouse_drag_start": "拇指加食指加中指來開始拖拽",
            "media_volume_up": "拇指向上來增加音量",
            "media_volume_down": "拇指向下來降低音量",
            "mode_switch": "蠻牛角手勢（拇指+食指+小拇指）來切換模式"
        }
        return help_texts.get(gesture_name, "自訂手勢")
    
    def apply_template(self, pattern):
        """應用手勢模板"""
        for i, checkbox in enumerate(self.finger_checkboxes):
            checkbox.setChecked(bool(pattern[i]))
        self.update_gesture_preview()
    
    def update_gesture_preview(self):
        """更新手勢預覽"""
        if not self.current_editing_gesture:
            return
            
        current_fingers = [int(checkbox.isChecked()) for checkbox in self.finger_checkboxes]
        preview_text = self.config.fingers_to_string(current_fingers)
        binary_text = ''.join(map(str, current_fingers))
        
        self.preview_label.setText(f"手勢預覽: {preview_text}")
        self.binary_preview.setText(f"二進制: {binary_text}")
        
        # 視覺化預覽
        visual_map = {
            (0, 0, 0, 0, 0): "✊",  # 握拳
            (0, 1, 0, 0, 0): "👆",  # 食指
            (1, 0, 0, 0, 0): "👍",  # 拇指
            (0, 1, 1, 0, 0): "✌️",   # 勝利
            (1, 1, 0, 0, 0): "👌",  # OK
            (0, 1, 1, 1, 0): "🤟",  # 三指
            (0, 1, 1, 1, 1): "🤚",  # 四指
            (1, 1, 1, 1, 1): "🖐️",   # 張手
            (0, 1, 0, 0, 1): "🤘",  # 搖滾
            (1, 1, 0, 0, 1): "🤟",  # 蠻牛角
        }
        visual = visual_map.get(tuple(current_fingers), "🖐️")
        self.visual_preview.setText(visual)
    
    def _check_system_gesture_conflict(self, fingers, exclude_gesture=None):
        """檢查是否與系統保留手勢衝突，返回衝突說明或None"""
        # 動態獲取當前系統手勢設定
        confirmation_gesture = self.config.get_gesture("system_confirmation")
        mode_switch_gesture = self.config.get_gesture("mode_switch")
    
        if exclude_gesture != "system_confirmation" and fingers == confirmation_gesture:
            gesture_desc = self.config.fingers_to_string(confirmation_gesture)
            return f"與確認手勢（{gesture_desc}）衝突！確認手勢用於識別操作手。"
        elif exclude_gesture != "mode_switch" and fingers == mode_switch_gesture:
            gesture_desc = self.config.fingers_to_string(mode_switch_gesture)
            return f"與模式切換手勢（{gesture_desc}）衝突！此手勢用於切換不同操作模式。"
        return None
    
    def get_gesture_category(self, gesture_name):
        """獲取手勢類別"""
        if gesture_name in ["system_confirmation", "mode_switch"]:
            return "系統"
        elif "timer" in gesture_name:
            return "計時器"
        elif "mouse" in gesture_name:
            return "滑鼠控制"
        elif "media" in gesture_name:
            return "媒體控制"
        else:
            return "其他"
    
    def test_gesture(self):
        """測試當前手勢 - 檢測系統保留手勢和同模式衝突"""
        if not self.current_editing_gesture:
            self.test_result.setText("❌ 請先選擇要測試的手勢")
            return
        
        current_fingers = [int(checkbox.isChecked()) for checkbox in self.finger_checkboxes]
        gesture_text = self.config.fingers_to_string(current_fingers)
        description = self.config.get_gesture_description(self.current_editing_gesture)
        
        # 檢查是否與系統保留手勢衝突
        system_conflict = self._check_system_gesture_conflict(current_fingers, self.current_editing_gesture)
        if system_conflict:
            self.test_result.setText(f"❌ 系統手勢衝突：\n{description} | {gesture_text}\n\n{system_conflict}")
            return
        
        # 獲取當前手勢的類別
        current_category = self.get_gesture_category(self.current_editing_gesture)
        
        # 只檢查同模式的手勢衝突
        same_mode_conflicts = []
        all_gestures = self.config.get_all_gestures()
        for name, pattern in all_gestures.items():
            if (name != self.current_editing_gesture and 
                pattern == current_fingers and 
                self.get_gesture_category(name) == current_category):
                same_mode_conflicts.append(self.config.get_gesture_description(name))
        
        result_text = f"✅ 測試結果:\n{description} | {gesture_text}\n"
        
        if same_mode_conflicts:
            result_text += f"⚠️ 同模式衝突: {', '.join(same_mode_conflicts)}"
        else:
            result_text += f"✅ 無同模式衝突"
        
        # 檢查跨模式衝突（僅作為信息提示，不阻止）
        cross_mode_conflicts = []
        for name, pattern in all_gestures.items():
            if (name != self.current_editing_gesture and 
                pattern == current_fingers and 
                self.get_gesture_category(name) != current_category):
                cross_mode_conflicts.append(f"{self.config.get_gesture_description(name)}({self.get_gesture_category(name)})")
        
        if cross_mode_conflicts:
            result_text += f"\n\n📝 跨模式重複（允許）: {', '.join(cross_mode_conflicts)}"
        
        self.test_result.setText(result_text)
    
    def save_current_gesture(self):
        """保存當前手勢 - 檢測系統保留手勢和同模式衝突"""
        if not self.current_editing_gesture:
            QMessageBox.warning(self, "警告", "請先選擇要編輯的手勢")
            return
        
        current_fingers = [int(checkbox.isChecked()) for checkbox in self.finger_checkboxes]
        
        # 檢查是否與系統保留手勢衝突
        system_conflict = self._check_system_gesture_conflict(current_fingers, self.current_editing_gesture)
        if system_conflict:
            QMessageBox.critical(
                self, 
                '系統手勢衝突', 
                f'❌ 無法保存！\n\n{system_conflict}\n\n請選擇其他手勢組合。',
                QMessageBox.Ok
            )
            return
        
        # 獲取當前手勢的類別
        current_category = self.get_gesture_category(self.current_editing_gesture)
        
        # 只檢查同模式的手勢衝突
        same_mode_conflicts = []
        all_gestures = self.config.get_all_gestures()
        for name, pattern in all_gestures.items():
            if (name != self.current_editing_gesture and 
                pattern == current_fingers and 
                self.get_gesture_category(name) == current_category):
                same_mode_conflicts.append(self.config.get_gesture_description(name))
        
        if same_mode_conflicts:
            reply = QMessageBox.question(
                self, '同模式衝突警告', 
                f'此手勢與同模式的以下手勢衝突:\n{", ".join(same_mode_conflicts)}\n\n'
                f'同模式內的手勢衝突會導致功能異常。\n是否仍要保存？',
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply == QMessageBox.No:
                return
        
        if self.config.set_gesture(self.current_editing_gesture, current_fingers):
            QMessageBox.information(self, "成功", f"手勢 '{self.config.get_gesture_description(self.current_editing_gesture)}' 已保存")
            self.load_gesture_list()  # 重新載入列表
            log(f"手勢設定已保存: {self.current_editing_gesture} = {current_fingers}")
        else:
            QMessageBox.critical(self, "錯誤", "保存手勢失敗")
    
    def reset_current_gesture(self):
        """重置當前手勢為預設值"""
        if not self.current_editing_gesture:
            QMessageBox.warning(self, "警告", "請先選擇要重置的手勢")
            return
        
        reply = QMessageBox.question(
            self, '確認重置', 
            f"確定要將 '{self.config.get_gesture_description(self.current_editing_gesture)}' 重置為預設值嗎？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            default_fingers = self.config.default_gestures.get(self.current_editing_gesture, [0, 0, 0, 0, 0])
            
            if self.config.set_gesture(self.current_editing_gesture, default_fingers):
                self.load_gesture_settings(self.current_editing_gesture)
                self.load_gesture_list()
                QMessageBox.information(self, "成功", "手勢已重置為預設值")
            else:
                QMessageBox.critical(self, "錯誤", "重置手勢失敗")
    
    def reset_all_gestures(self):
        """重置所有手勢為預設值"""
        reply = QMessageBox.question(
            self, '確認重置', 
            "⚠️ 確定要將所有手勢重置為預設值嗎？\n這將覆蓋所有自訂設定！",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            if self.config.reset_to_default():
                self.load_gesture_list()
                if self.current_editing_gesture:
                    self.load_gesture_settings(self.current_editing_gesture)
                QMessageBox.information(self, "成功", "所有手勢已重置為預設值")
            else:
                QMessageBox.critical(self, "錯誤", "重置失敗")
    
    def copy_gesture_config(self):
        """複製手勢設定到剪貼簿"""
        if not self.current_editing_gesture:
            QMessageBox.warning(self, "警告", "請先選擇要複製的手勢")
            return
        
        current_fingers = [int(checkbox.isChecked()) for checkbox in self.finger_checkboxes]
        config_text = f'"{self.current_editing_gesture}": {current_fingers}'
        
        clipboard = QApplication.clipboard()
        clipboard.setText(config_text)
        
        QMessageBox.information(self, "成功", f"手勢設定已複製到剪貼簿:\n{config_text}")
    
    def import_settings(self):
        """匯入設定檔案"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "匯入手勢設定", "", "JSON files (*.json);;All files (*.*)"
        )
        
        if file_path:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    imported_gestures = json.load(f)
                
                # 驗證格式並檢查系統保留手勢衝突
                conflicting_gestures = []
                for name, pattern in imported_gestures.items():
                    if not isinstance(pattern, list) or len(pattern) != 5:
                        raise ValueError(f"無效的手勢格式: {name}")
                    if not all(isinstance(x, int) and x in [0, 1] for x in pattern):
                        raise ValueError(f"手勢數值必須為0或1: {name}")
                    
                    # 檢查是否與系統保留手勢衝突
                    conflict_reason = self._check_system_gesture_conflict(pattern, name)
                    if conflict_reason:
                        conflicting_gestures.append(f"{name} ({self.config.get_gesture_description(name)}) - {conflict_reason}")
                
                # 如果有系統保留手勢衝突，顯示警告
                if conflicting_gestures:
                    conflict_message = f"⚠️ 匯入檔案中發現與系統保留手勢衝突的設定：\n\n"
                    for gesture in conflicting_gestures:
                        conflict_message += f"• {gesture}\n"
                    conflict_message += f"\n系統保留手勢無法被覆蓋，這些衝突的手勢將被跳過。\n"
                    conflict_message += f"其他手勢正常匯入。\n\n是否繼續匯入？"
                    
                    reply = QMessageBox.question(
                        self, '系統手勢衝突', 
                        conflict_message,
                        QMessageBox.Yes | QMessageBox.No,
                        QMessageBox.No
                    )
                    if reply == QMessageBox.No:
                        return
                
                # 過濾掉與系統保留手勢衝突的手勢
                filtered_gestures = {}
                for name, pattern in imported_gestures.items():
                    if not self._check_system_gesture_conflict(pattern, name):
                        filtered_gestures[name] = pattern
                
                import_count = len(filtered_gestures)
                skip_count = len(imported_gestures) - import_count
                
                message = f"找到 {len(imported_gestures)} 個手勢設定"
                if skip_count > 0:
                    message += f"，其中 {skip_count} 個因與系統保留手勢衝突被跳過"
                message += f"。\n將匯入 {import_count} 個有效手勢設定，是否要匯入並覆蓋現有設定？"
                
                reply = QMessageBox.question(
                    self, '確認匯入', 
                    message,
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No
                )
                
                if reply == QMessageBox.Yes:
                    success_count = 0
                    for name, pattern in filtered_gestures.items():
                        if self.config.set_gesture(name, pattern):
                            success_count += 1
                    
                    self.load_gesture_list()
                    
                    result_message = f"已成功匯入 {success_count}/{import_count} 個手勢設定"
                    if skip_count > 0:
                        result_message += f"\n（{skip_count} 個衝突手勢已跳過）"
                    
                    QMessageBox.information(self, "成功", result_message)
                    
            except Exception as e:
                QMessageBox.critical(self, "匯入失敗", f"匯入設定檔案時發生錯誤:\n{str(e)}")
    
    def export_settings(self):
        """匯出設定檔案"""
        file_path, _ = QFileDialog.getSaveFileName(
            self, "匯出手勢設定", "gesture_settings_backup.json", "JSON files (*.json);;All files (*.*)"
        )
        
        if file_path:
            try:
                all_gestures = self.config.get_all_gestures()
                
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(all_gestures, f, ensure_ascii=False, indent=2)
                
                QMessageBox.information(self, "成功", f"手勢設定已匯出到:\n{file_path}")
                log(f"手勢設定已匯出: {file_path}")
                
            except Exception as e:
                QMessageBox.critical(self, "匯出失敗", f"匯出設定檔案時發生錯誤:\n{str(e)}")
    
    def closeEvent(self, event):
        """關閉事件處理"""
        try:
            log("設定對話框正在關閉...")
            
            # 立即接受關閉事件，不做複雜處理
            event.accept()
            
            # 在關閉後進行清理（使用QTimer延遲執行）
            QTimer.singleShot(100, self.cleanup_resources)
            
        except Exception as e:
            log(f"關閉設定對話框時發生錯誤: {e}")
            event.accept()  # 無論如何都要關閉
    
    def cleanup_resources(self):
        """清理資源 - 延遲執行"""
        try:
            self.current_editing_gesture = None
            if hasattr(self, 'finger_checkboxes'):
                self.finger_checkboxes.clear()
            log("設定對話框資源已清理")
        except Exception as e:
            log(f"清理設定對話框資源時發生錯誤: {e}")

def open_qt_settings(parent=None):
    """開啟 Qt 版本的設定對話框"""
    try:
        log("正在開啟設定對話框...")
        
        # 創建對話框
        dialog = QtGestureSettingsDialog(parent)
        
        # 設定對話框屬性
        dialog.setAttribute(Qt.WA_DeleteOnClose, True)  # 關閉時自動刪除
        dialog.setModal(True)
        
        # 顯示對話框
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()
        
        # 使用非阻塞方式執行對話框
        result = dialog.exec_()
        
        # 立即處理結果
        success = (result == QDialog.Accepted)
        log(f"設定對話框關閉: {'確認' if success else '取消'}")
        
        # 強制處理所有待處理的事件
        QApplication.processEvents()
        
        return success
        
    except Exception as e:
        log(f"開啟設定對話框錯誤: {e}")
        if parent:
            QMessageBox.critical(parent, "錯誤", f"無法開啟設定對話框:\n{str(e)}")
        return False
    
# 主程式測試
if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    
    # 設置深色主題
    app.setStyle('Fusion')
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(43, 43, 43))
    palette.setColor(QPalette.WindowText, Qt.white)
    palette.setColor(QPalette.Base, QColor(30, 30, 30))
    palette.setColor(QPalette.AlternateBase, QColor(43, 43, 43))
    palette.setColor(QPalette.ToolTipBase, Qt.black)
    palette.setColor(QPalette.ToolTipText, Qt.white)
    palette.setColor(QPalette.Text, Qt.white)
    palette.setColor(QPalette.Button, QColor(43, 43, 43))
    palette.setColor(QPalette.ButtonText, Qt.white)
    palette.setColor(QPalette.BrightText, Qt.red)
    palette.setColor(QPalette.Link, QColor(42, 130, 218))
    palette.setColor(QPalette.Highlight, QColor(42, 130, 218))
    palette.setColor(QPalette.HighlightedText, Qt.black)
    app.setPalette(palette)
    
    # 開啟設定對話框
    open_qt_settings()
    
    sys.exit()