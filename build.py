"""
VoiceType 打包腳本
將整個專案打包成單一 .exe 檔案，雙擊即可執行

用法：
  python build.py

產出：
  dist/windows/VoiceType.exe  (單一可執行檔)

需求：
  pip install pyinstaller
"""

import os
import sys
import subprocess
from pathlib import Path

ROOT = Path(__file__).parent
DIST = ROOT / "dist" / "windows"


def check_pyinstaller():
    try:
        import PyInstaller
        print(f"[OK] PyInstaller {PyInstaller.__version__}")
    except ImportError:
        print("[INFO] PyInstaller not found, installing...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
        print("[OK] PyInstaller installed")


def build():
    print("=" * 50)
    print("  VoiceType Build Tool")
    print("=" * 50)

    check_pyinstaller()

    if sys.platform != "win32":
        raise SystemExit("Use the macOS or Ubuntu platform build script.")

    subprocess.check_call([sys.executable, "packaging/prepare_model.py"], cwd=ROOT)
    # 確認 icon 存在，沒有就建立一個
    icon_path = ROOT / "assets" / "icon.ico"
    if not icon_path.exists():
        create_default_icon(icon_path)

    # PyInstaller 指令
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--distpath=dist/windows",
        "--onefile",                        # 單一 exe
        "--windowed",                       # 不顯示 console（系統托盤模式）
        "--name=VoiceType",                 # exe 名稱
        f"--icon={icon_path}",              # 應用圖示
        # 嵌入資料檔
        f"--add-data=ui/settings.html{os.pathsep}ui",
        # Hidden imports（PyInstaller 可能漏抓的模組）
        f"--add-data=assets/whisper-tiny{os.pathsep}assets/whisper-tiny",
        f"--add-data=assets/WHISPER-LICENSE.txt{os.pathsep}assets",
        "--collect-binaries=ctranslate2",
        "--collect-submodules=av",
        "--collect-data=faster_whisper",
        "--hidden-import=pystray._win32",
        "--hidden-import=PIL.Image",
        "--hidden-import=sounddevice",
        "--hidden-import=_sounddevice_data",
        "--hidden-import=cffi",
        "--collect-all=sounddevice",
        "--collect-all=_sounddevice_data",
        "--hidden-import=numpy",
        "--hidden-import=httpx",
        "--hidden-import=httpx._transports",
        "--hidden-import=httpx._transports.default",
        "--hidden-import=httpcore",
        "--hidden-import=httpcore._backends",
        "--hidden-import=httpcore._backends.sync",
        "--hidden-import=h11",
        "--hidden-import=certifi",
        "--hidden-import=pyperclip",
        "--hidden-import=pyautogui",
        "--hidden-import=keyboard",
        "--hidden-import=keyboard._winkeyboard",
        # 排除不需要的大型套件
        "--exclude-module=tkinter",
        "--exclude-module=matplotlib",
        "--exclude-module=scipy",
        "--exclude-module=pandas",
        "--exclude-module=torch",
        "--exclude-module=tensorflow",
        "--exclude-module=cv2",
        "--exclude-module=opencv-python",
        "--exclude-module=IPython",
        "--exclude-module=jedi",
        "--exclude-module=pygments",
        "--exclude-module=pytest",
        "--exclude-module=yapf",
        "--exclude-module=parso",
        "--exclude-module=onnxruntime",
        "--exclude-module=websockets",
        # 主程式
        f"--manifest={ROOT / 'assets' / 'VoiceType.exe.manifest'}",
        "main.py",
    ]

    print(f"\n[BUILD] Starting...\n")

    result = subprocess.run(cmd, cwd=str(ROOT))

    if result.returncode == 0:
        exe_path = DIST / "VoiceType.exe"
        if exe_path.exists():
            size_mb = exe_path.stat().st_size / (1024 * 1024)
            print(f"\n{'=' * 50}")
            print(f"  [OK] Build successful!")
            print(f"  Output: {exe_path}")
            print(f"  Size: {size_mb:.1f} MB")
            print(f"{'=' * 50}")
            print(f"\n  Double-click VoiceType.exe to start")
            print(f"  First run will auto-open settings page")
        else:
            raise SystemExit("Missing VoiceType.exe")
    else:
        print(f"\n[ERROR] Build failed (exit code: {result.returncode})")
        raise SystemExit(result.returncode)


def create_default_icon(icon_path: Path):
    """用 Pillow 建立一個簡單的橙色麥克風圖示"""
    icon_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        from PIL import Image, ImageDraw

        sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
        images = []

        for size in sizes:
            img = Image.new("RGBA", size, (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            w, h = size
            pad = w // 10

            # 橙色圓形背景
            draw.ellipse([pad, pad, w - pad, h - pad], fill=(249, 115, 22, 255))

            # 白色麥克風
            mic_w = w // 5
            mic_h = h // 3
            cx, cy = w // 2, h // 2 - h // 10
            draw.rounded_rectangle(
                [cx - mic_w, cy - mic_h, cx + mic_w, cy + mic_h // 2],
                radius=mic_w,
                fill=(255, 255, 255, 255),
            )
            # 底座
            stand_w = w // 10
            draw.rectangle(
                [cx - stand_w, cy + mic_h // 2, cx + stand_w, cy + mic_h],
                fill=(255, 255, 255, 255),
            )
            draw.line(
                [cx - mic_w, cy + mic_h, cx + mic_w, cy + mic_h],
                fill=(255, 255, 255, 255),
                width=max(1, w // 20),
            )
            images.append(img)

        images[0].save(str(icon_path), format="ICO", sizes=[(s[0], s[1]) for s in sizes], append_images=images[1:])
        print(f"[OK] Default icon created: {icon_path}")
    except ImportError:
        print("[WARN] Pillow not installed, skipping icon creation")


if __name__ == "__main__":
    build()
