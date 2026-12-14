import base64
import json
import os
import sys
from github3 import login

REPO_OWNER = "0xNejiHyuga"
REPO_NAME = "chapter-7"
BRANCH = "main"
DATA_PATH = "data/abc/"
OUTPUT_DIR = "decoded"


def connect_to_github():
    token = open("mytoken.txt").read().strip()
    gh = login(token=token)
    repo = gh.repository(REPO_OWNER, REPO_NAME)
    branch = repo.branch(BRANCH)
    return gh, repo, branch


def list_data_files(repo, branch):
    """Возвращает список путей файлов в data/abc/."""
    tree = branch.commit.commit.tree.to_tree().recurse()
    files = []
    for entry in tree.tree:
        if entry.path.startswith(DATA_PATH) and entry.path.endswith(".data"):
            files.append(entry.path)
    return files


import requests

def download_file(repo, path):
    contents = repo.file_contents(path, ref=BRANCH)
    if contents.content:
        return contents.content
    # Для больших файлов GitHub возвращает пустой content и download_url
    token = open("mytoken.txt").read().strip()
    headers = {"Authorization": f"token {token}"}
    r = requests.get(contents.download_url, headers=headers)
    r.raise_for_status()
    # download_url возвращает сырые байты, кодируем в base64 для единообразия
    return base64.b64encode(r.content).decode()


def decode_screenshot(raw_from_github):
    # Слой 1: base64 от GitHub API
    layer1 = base64.b64decode(raw_from_github)
    # Слой 2: base64 от store_module_result
    layer2 = base64.b64decode(layer1)
    # Теперь layer2 — строка вида b"SCREENSHOT_BASE64:iVBORw0KGgo..."
    text = layer2.decode("utf-8")
    if not text.startswith("SCREENSHOT_BASE64:"):
        raise ValueError("Не похоже на скриншот")
    # Слой 3: base64 самого PNG
    png_b64 = text.split(":", 1)[1]
    png_bytes = base64.b64decode(png_b64)
    return png_bytes

def decode_payload(raw_b64):
    layer1 = base64.b64decode(raw_b64)
    print(f"    [DEBUG] layer1 first 40: {layer1[:40]!r}")
    layer2 = base64.b64decode(layer1)
    print(f"    [DEBUG] layer2 first 40: {layer2[:40]!r}")
    try:
        return layer2.decode("utf-8")
    except UnicodeDecodeError:
        return layer2


def classify_and_save(path, decoded, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    base = os.path.basename(path).replace(".data", "")

    # Если bytes — пробуем декодировать в UTF-8
    if isinstance(decoded, bytes):
        try:
            decoded = decoded.decode("utf-8")
        except UnicodeDecodeError:
            # бинарные данные (PNG и т.п.)
            out_path = os.path.join(output_dir, f"{base}.bin")
            with open(out_path, "wb") as f:
                f.write(decoded)
            return out_path, "binary"

    # Теперь decoded — строка. Убираем пробелы/переносы по краям
    text = decoded.strip()

    # Скриншот
    if text.startswith("SCREENSHOT_BASE64:"):
        b64 = text.split(":", 1)[1].strip()
        png_bytes = base64.b64decode(b64)
        out_path = os.path.join(output_dir, f"{base}.png")
        with open(out_path, "wb") as f:
            f.write(png_bytes)
        return out_path, "screenshot"

    # dirlister: список в квадратных скобках
    if text.startswith("[") and text.endswith("]"):
        out_path = os.path.join(output_dir, f"{base}.txt")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(text)
        return out_path, "dirlister"

    # environment: environ({...})
    if text.startswith("environ("):
        out_path = os.path.join(output_dir, f"{base}.env.txt")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(text)
        return out_path, "environment"

    # Всё остальное — текстом, если получилось
    out_path = os.path.join(output_dir, f"{base}.txt")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(text)
    return out_path, "text"

def main():
    print("[*] Подключаемся к GitHub...")
    gh, repo, branch = connect_to_github()

    print("[*] Ищем файлы в data/abc/...")
    files = list_data_files(repo, branch)
    if not files:
        print("[!] Файлов не найдено")
        return

    print(f"[*] Найдено {len(files)} файлов")

    stats = {"screenshot": 0, "dirlister": 0, "environment": 0, "text": 0, "binary": 0, "unknown": 0}
    for path in files:
        print(f"[*] Обрабатываем: {path}")
        try:
            raw = download_file(repo, path)
            decoded = decode_payload(raw)
            out_path, kind = classify_and_save(path, decoded, OUTPUT_DIR)
            stats[kind] += 1
            print(f"    -> {kind}: {out_path}")
        except Exception as e:
            print(f"    [!] Ошибка: {e}")

    print("\n[*] Готово. Статистика:")
    for kind, count in stats.items():
        print(f"    {kind}: {count}")


if __name__ == "__main__":
    main()