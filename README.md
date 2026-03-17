# Gesture Control System

以攝影機手勢辨識為核心的桌面控制系統，使用 `PyQt5` 建立 GUI，並整合手勢計時器、滑鼠控制、媒體音量控制與可自訂手勢設定。

## 功能特色

- 即時攝影機手部偵測與手勢辨識
- 三種操作模式
- `Timer`：用手勢設定分鐘數、開始、暫停、重置
- `Mouse Control`：移動滑鼠、左鍵、右鍵、拖曳
- `Media Mode`：控制系統音量
- 支援操作手確認機制，避免多人入鏡時誤觸
- 支援自訂手勢設定，會儲存在 `gesture_config.json`
- 提供設定視窗，可匯入、匯出與重置手勢配置

## 專案結構

- `qt_gesture_app.py`：主程式入口與主視窗
- `qt_gesture_handler.py`：各模式手勢邏輯整合
- `qt_gesture_settings.py`：手勢設定視窗
- `hand_tracking_system.py`：操作手確認、多手處理與控制權管理
- `timer_module.py`：倒數計時功能
- `mouse_module.py`：滑鼠控制功能
- `cross_platform_volume.py`：跨平台音量控制
- `gesture_config.py`：手勢設定讀寫與預設值
- `gesture_config.json`：目前手勢設定檔
- `main_window.ui`：Qt Designer UI 檔
- `utils.py`：日誌與影像顯示工具

## 執行需求

- Python 3.10 以上
- 可用攝影機
- 桌面環境允許程式控制滑鼠與音量
- macOS 若要正常控制滑鼠/鍵盤，需在系統設定開啟輔助使用權限

## 安裝方式

先建立虛擬環境後安裝常用依賴：

```bash
python -m venv .venv
source .venv/bin/activate
pip install PyQt5 opencv-python numpy cvzone mediapipe pyautogui
```

如果你在 Windows 上執行，虛擬環境啟用可改用：

```bash
.venv\Scripts\activate
```

## 啟動方式

```bash
python qt_gesture_app.py
```

程式啟動後會：

1. 載入主視窗 `main_window.ui`
2. 尋找可用攝影機
3. 啟動手勢辨識
4. 進入模式選擇頁面

## 手勢設定

手勢設定儲存在 `gesture_config.json`，格式為 5 位陣列：

- `[拇指, 食指, 中指, 無名指, 小拇指]`
- `1` 代表伸出
- `0` 代表收起

例如：

```json
"mouse_left_click": [1, 1, 0, 0, 0]
```

代表拇指與食指伸出。

系統內含兩個保留手勢：

- `system_confirmation`：確認目前操作手
- `mode_switch`：切換模式

自訂手勢時應避免與這兩類衝突。

## 模式說明

### 1. Timer

- 用不同手指組合設定 `1` 到 `5` 分鐘
- 可透過手勢開始、暫停、重置倒數
- 倒數結束後會播放提醒音

### 2. Mouse Control

- 食指移動控制游標
- 支援左鍵、右鍵與拖曳
- 畫面中會顯示控制區域輔助操作

### 3. Media Mode

- 使用手勢調整系統音量
- 依不同平台使用不同音量控制方式

## 注意事項

- `pyautogui.FAILSAFE` 已被關閉，滑鼠不會因移到角落自動停止
- 如果系統沒有授權滑鼠/鍵盤控制，滑鼠與媒體功能可能失效
- 若攝影機異常，程式內有攝影機重新恢復機制，並支援 `Ctrl+R`
- 日誌會輸出到執行目錄中的 `gesture_system_log.txt`

## 可延伸方向

- 補上 `requirements.txt`
- 補上手勢對照圖片或 GIF
- 增加更多媒體控制功能，例如播放 / 暫停、上一首、下一首
- 將手勢辨識與 UI 狀態更新再進一步模組化

## 參考

- `Term Project Report.pdf`：專題報告

