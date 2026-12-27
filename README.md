# VoiceType 0.2.1 跨平台語音輸入

在輸入欄按住快捷鍵說話，放開後辨識。VoiceType 先把結果寫入系統剪貼簿，再確認原本的焦點。若偵測到你已切換視窗、焦點無法辨識或選擇「僅複製」，程式會提示手動貼上。它不會把其他視窗拉到最前面或按 Enter。

| 桌面 | 預設操作 | 輸出 |
| --- | --- | --- |
| Windows | 按住右 Alt | 核對程序、前景視窗及焦點控制項，再按 Ctrl+V |
| macOS | 按住右 Option | 核對前景程式與輔助使用元素，再按 ⌘V |
| Ubuntu X11 | 按住 F9 | 核對 X11 焦點視窗，再按 Ctrl+V。常見終端機改用 Ctrl+Shift+V |
| Ubuntu Wayland | 選單或自訂快捷鍵按一次開始，再按一次結束 | 複製後手動按 Ctrl+V |

**使用限制**　瀏覽器和 Electron 有時讓多個欄位共用同一個系統視窗代號。因此同一視窗內換欄位、切分頁或移動插入點，程式未必能辨識。需要自行決定貼上位置時，請選「僅複製」。兩種模式都會覆寫剪貼簿。

## 下載 0.2.1

| 平台 | 下載檔案 |
| --- | --- |
| Windows x64 | [VoiceType.exe](https://github.com/ryanhuge/voicetype/releases/download/v0.2.1/VoiceType.exe) |
| macOS · Apple Silicon | [VoiceType.app（arm64）](https://github.com/ryanhuge/voicetype/releases/download/v0.2.1/VoiceType-0.2.1-macOS-arm64.zip) |
| macOS · Intel | [VoiceType.app（x86_64）](https://github.com/ryanhuge/voicetype/releases/download/v0.2.1/VoiceType-0.2.1-macOS-x86_64.zip) |
| Ubuntu 26.04 amd64 | [DEB 安裝包](https://github.com/ryanhuge/voicetype/releases/download/v0.2.1/voicetype_0.2.1_amd64.deb) · [amd64 執行檔壓縮包](https://github.com/ryanhuge/voicetype/releases/download/v0.2.1/VoiceType-0.2.1-Ubuntu-amd64.tar.gz) |

[版本說明及原始碼](https://github.com/ryanhuge/voicetype/releases/tag/v0.2.1) · [SHA-256 校驗碼](https://github.com/ryanhuge/voicetype/releases/download/v0.2.1/SHA256SUMS.txt)

## 自動備援

0.2.1 預設開啟自動備援，包括從舊版升級的設定。可在「API 金鑰」頁關閉。

| 階段 | 預設順序 | 所有服務失敗時 |
| --- | --- | --- |
| 語音辨識 | Groq → OpenAI → 本機 Whisper Tiny | 顯示辨識失敗，維持剪貼簿原狀 |
| 文字修飾 | OpenAI → Groq → Claude | 輸出未修飾的辨識原文 |

每次只請求一家服務，成功即停止。額度不足、限流、逾時或連線失敗時會自動改試下一家，略過未填金鑰的服務。**備援可能讓同一段錄音或文字傳給多家服務商，並產生各自的 API 費用。** 若自行指定其他雲端首選，會先試該服務，再依表中順序嘗試其餘服務。服務的模型名稱不跨平台沿用。系統匣可查看最近實際採用的辨識和修飾服務。

辨識和修飾各自計時。若服務回傳有效的 `Retry-After`，最長暫停一天。沒有指示時，限流、額度或授權錯誤暫停 60 秒，其他錯誤暫停 10 秒。到期後下一次口述會再試首選。更新金鑰後可按「重新載入設定」清除等待時間。

如需全程離線，請同時選「本地 Whisper」的 Tiny 和「保留原文」。指定本地辨識時，錄音不會改送雲端。選 Ollama 或保留原文時，文字不會改送其他修飾服務。各安裝包內含 [Whisper Tiny 多語模型](https://huggingface.co/Systran/faster-whisper-tiny) 與 [模型授權](assets/WHISPER-LICENSE.txt)。其他本機模型第一次使用時需下載。原始碼使用者可先執行 `python packaging/prepare_model.py` 下載並核對 Tiny 模型。

## 第一次設定

1. 從系統匣或選單列開啟「設定」。首次缺少必要金鑰時會自動開啟本機設定頁。
2. 語音辨識可選 Groq 或 OpenAI。文字修飾可選「保留原文」、OpenAI、Claude、Groq 或 Ollama。預設使用 Groq 辨識和 OpenAI 修飾。選「保留原文」可省去第二次請求。
3. 只填入所選服務需要的 API 金鑰。儲存後，若更換快捷鍵或辨識引擎，請在待機時從選單按「重新載入設定」。
4. 先用空白文件測試兩次。綠色為待機、紅色為錄音、橘色為處理、灰色表示錯誤。從選單可查看狀態與操作提示。

雲端辨識會送出音訊與字典提示，雲端修飾會送出文字、字典與提示詞。語境適應在本機判別程式類型。API 金鑰以明文保存在使用者設定檔，請勿分享該檔。網頁的「匯出設定」會排除金鑰及 Ollama 端點。

## Windows

先結束舊版，再執行下載的 `VoiceType.exe`。沿用 `%APPDATA%\voicetype\config.json`，啟用「隨 Windows 啟動」時會登記目前的執行位置。請先將程式放到固定位置。

使用 Python 3.10 以上從原始碼建置可執行下列命令。

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller
.venv\Scripts\python.exe build.py
```

## macOS

請依晶片下載對應的 ZIP，解壓縮後將 `VoiceType.app` 移到「應用程式」並開啟。這兩個版本尚未使用 Apple Developer ID 簽署，也沒有經過 Apple 公證。macOS 可能會阻止首次開啟。

在「系統設定 → 隱私權與安全性」允許 VoiceType 使用麥克風、輔助使用及輸入監控，再重新開啟。可改用 F9，部分鍵盤需按 Fn+F9。設定存於 `~/Library/Application Support/voicetype/config.json`。

### 從原始碼建置

將原始碼解壓縮到可寫入的資料夾，準備 Python 3.10 以上與網路連線。開啟根目錄的 **Start VoiceType.command**。首次會建立虛擬環境、安裝套件、建置、執行測試，再開啟 `dist/macos/VoiceType.app`。也可在該資料夾執行以下命令。

```bash
bash "Start VoiceType.command"
```

產物架構跟隨 Mac 上的 Python。重新建置時執行 `bash "packaging/macos/Build VoiceType.command"`。建置成功後可將 App 移到「應用程式」。

## Ubuntu

在有桌面環境的 Ubuntu 26.04，從安裝包所在資料夾執行以下命令。套件透過 apt 安裝相依項目。請用一般使用者啟動 VoiceType。

```bash
sudo apt install ./voicetype_0.2.1_amd64.deb
voicetype --check
voicetype
```

使用 amd64 執行檔壓縮包時，先將整個資料夾解開，保留 `_internal`。此版本內含 Python 環境，仍需桌面服務與剪貼簿工具。

```bash
sudo apt install libportaudio2 xdotool xsel wl-clipboard
tar -xzf VoiceType-0.2.1-Ubuntu-amd64.tar.gz
./VoiceType/VoiceType --check
./VoiceType/VoiceType
```

GNOME 桌面需要啟用 AppIndicator 才看得到選單。Wayland 使用者可在「設定 → 鍵盤 → 自訂捷徑」把一組按鍵設為執行 `voicetype --toggle`。壓縮包使用者請改用執行檔完整路徑並加上 `--toggle`。VoiceType 需先啟動。設定檔預設為 `~/.config/voicetype/config.json`，亦支援 `XDG_CONFIG_HOME`。

若發行版缺少 deb 所需的 Python 套件，可試用原始碼啟動腳本，需 Python 3.10 以上。較早的 Ubuntu 版本尚未實測。

```bash
sudo apt install python3-venv python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1 libportaudio2 python3-xlib xdotool xsel wl-clipboard
bash packaging/ubuntu/start.sh
```

原始碼版的切換命令為 `bash /完整路徑/packaging/ubuntu/start.sh --toggle`。建置 amd64 執行檔壓縮包時，請在具有系統 GTK、PyGObject 及 requirements.txt 相依套件的 Ubuntu 26.04 amd64 Python 環境安裝 PyInstaller，依序執行 `bash packaging/ubuntu/build-binary.sh` 與 `bash packaging/ubuntu/build.sh` 產生壓縮包及 deb。

## 開發與驗證

- `core/session.py` 依序處理錄音、停止、辨識和輸出。逾時的舊任務不能再寫入剪貼簿。錄音短於 0.3 秒會略過。整體處理上限 180 秒。若已辨識完成但修飾逾時，會交付原文。
- `core/desktop/` 分別處理各平台快捷鍵、焦點判定、剪貼簿和系統匣。音訊與文字供應商可獨立替換。
- `python -m unittest discover -s tests -q` 驗證流程、設定、焦點變化與模擬 API。平台專屬測試會在其他系統略過。
- `python main.py --check` 檢查套件載入和選單建立。另可用 `python main.py --check-local` 以靜音資料進行本機辨識檢查。兩者均不錄音、不測試金鑰。
- Windows 可用 `python tests/windows_focus_smoke.py`，在空白草稿點一下後連按兩次 F9。每次應接續貼入一個 `VoiceTypeTest`。這項測試覆寫剪貼簿，使用固定辨識文字，四分鐘後結束。
- Ubuntu 安裝新版 deb 後，以 `dbus-run-session -- python3 tests/wayland_smoke.py` 驗證系統匣與切換命令。它模擬音訊、辨識及剪貼簿。WSLg 缺少完整桌面服務，可能出現 GTK 縮放或 AppIndicator 警告。
- 安裝 Xvfb 後，可用 `WAYLAND_DISPLAY= XDG_SESSION_TYPE=x11 dbus-run-session -- xvfb-run -a python3 tests/x11_smoke.py` 驗證真實 X11 按鍵、中文剪貼簿和貼上事件。

0.2.0 的 Windows 焦點測試以固定文字在 VS Code、Claude 桌面提示詞欄、Antigravity 訊息欄及 Chrome 中的 ChatGPT 網頁連續貼上兩次。未測試 ChatGPT 桌面版、真實麥克風或付費 API。Ubuntu 的驗證環境是 WSL 26.04，macOS 在 GitHub Actions 的兩種架構上執行單元測試和打包後的啟動檢查，尚未實測麥克風權限及其他程式的輸入焦點。

[版本紀錄](CHANGELOG.md) · [授權](LICENSE)
