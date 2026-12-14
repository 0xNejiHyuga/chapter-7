import os
import base64
import subprocess
import tempfile

def run(**args):
    print("[*] In screenshot module.")
    
    # Создаём временный файл для скриншота
    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    tmp_path = tmp.name
    tmp.close()
    
    try:
        # Пробуем разные инструменты в зависимости от окружения
        if os.environ.get("WAYLAND_DISPLAY"):
            # Wayland (Hyprland, Sway, GNOME Wayland)
            result = subprocess.run(
                ["grim", tmp_path],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode != 0:
                # fallback на grim с выводом в stdout
                result = subprocess.run(
                    ["grim", "-"],
                    capture_output=True, timeout=10
                )
                if result.returncode == 0:
                    with open(tmp_path, "wb") as f:
                        f.write(result.stdout)
                else:
                    return f"grim failed: {result.stderr}"
        elif os.environ.get("DISPLAY"):
            # X11 (Xorg, XWayland)
            result = subprocess.run(
                ["import", "-window", "root", tmp_path],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode != 0:
                result = subprocess.run(
                    ["scrot", tmp_path],
                    capture_output=True, text=True, timeout=10
                )
                if result.returncode != 0:
                    return f"X11 screenshot failed: {result.stderr}"
        else:
            return "No display server found (neither WAYLAND_DISPLAY nor DISPLAY)"
        
        # Читаем файл и кодируем в base64
        with open(tmp_path, "rb") as f:
            data = f.read()
        
        if not data:
            return "Screenshot file is empty"
        
        encoded = base64.b64encode(data).decode()
        return f"SCREENSHOT_BASE64:{encoded}"
    
    except subprocess.TimeoutExpired:
        return "Screenshot timed out"
    except Exception as e:
        return f"Screenshot error: {e}"
    finally:
        # Удаляем временный файл
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)