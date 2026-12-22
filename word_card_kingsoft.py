# word_card_kingsoft.py
import csv
import os
import sys
import re
import shutil
import json
import requests
import time
import uuid
from PIL import Image, ImageDraw, ImageFont
from pystardict import Dictionary

# ============ 配置区 ============
INPUT_FILE = "kingsoftword.csv"
INPUT_DOCX = ""
FONT_PATH_WORD = "C:/Windows/Fonts/msyh.ttc"
FONT_PATH_MEANING = "C:/Windows/Fonts/msyh.ttc"
FONT_PATH_PHONETIC = "C:/Windows/Fonts/calibri.ttf"
FONT_PATH_PHONETIC_CN = "C:/Windows/Fonts/msyh.ttc"
if not os.path.exists(FONT_PATH_PHONETIC):
    FONT_PATH_PHONETIC = "C:/Windows/Fonts/arial.ttf"

FONT_SIZE_WORD = 48
FONT_SIZE_PHONETIC = 24
FONT_SIZE_MEANING = 16
FONT_SIZE_MEANING_SUB = 13
FONT_SIZE_EN_DEF = 14
CARD_SIZE = (800, 600)
IMG_SIZE = (800, 200)
TEXT_MARGIN = 40
output_word_cards = r"D:\ai\comfy\word_card\iPad_Photo\output_word_cards"
IMG_DIR = "word_images"

IMG_CACHE_FILE = "img_url_cache.json"
EN_DEF_CACHE_FILE = "en_def_cache.json"

STARDICT_DIR = r"D:\ai\comfy\word_card\english-wordnet-2025-plus-stardict"
STARDICT_PREFIX = "english-wordnet-2025-plus-stardict"

PIXABAY_API_KEY = "57711752-f2c62fcfc7cc4bb6d37db67ba"

PROXY_HTTP = ""
PROXY_HTTPS = ""

COMFY_ENABLED = True
COMFY_URL = "http://127.0.0.1:8188"
COMFY_WORKFLOW = "workflow_api.json"
COMFY_POS_NODE = "6"
COMFY_POS_FIELD = "text"
COMFY_NEG_NODE = "7"
COMFY_NEG_FIELD = "text"
COMFY_TIMEOUT = 180

IMG_QUERY_OVERRIDE = {
    "key": "metal key object", "cold": "ice snow winter", "light": "lamp sunlight",
    "run": "person running", "eat": "person eating food", "father": "father family man",
    "mother": "mother family woman", "bank": "river bank water", "spring": "spring flowers nature",
    "fire": "fire flame", "book": "open book pages", "train": "train railway",
    "watch": "wrist watch", "bat": "baseball bat", "ring": "ring jewelry",
    "mouse": "computer mouse", "star": "star night sky", "plant": "green plant leaf",
    "water": "water wave", "time": "clock time",
}

Y_EN_DEF = 205
Y_WORD = 320
Y_PHONETIC = 400
Y_MEANING = 450

HEADERS = {"User-Agent": "Mozilla/5.0"}
# ============ 配置区已经结束 ============


# ============ StarDict (English) ============
_stardict = None

def _get_stardict():
    global _stardict
    if _stardict is None:
        try:
            _stardict = Dictionary(os.path.join(STARDICT_DIR, STARDICT_PREFIX))
            print("[init] StarDict (EN) loaded OK")
        except Exception as e:
            print("[init] StarDict (EN) failed: " + str(e))
            _stardict = False
    return _stardict if _stardict else None


def _clean_stardict_text(raw):
    if not raw:
        return None
    text = re.sub(r'<[^>]+>', ' ', str(raw))
    text = re.sub(r'\s+', ' ', text.replace('\n', ' ').replace('\r', ' ')).strip()
    senses = re.split(r'\s+\d+\.\s+', text)
    cleaned = []
    for s in senses:
        s = s.strip()
        if len(s) > 10:
            cleaned.append(re.sub(r'^[a-zA-Z\-]+\s*[-–]\s*', '', s))
        if len(cleaned) >= 3:
            break
    if cleaned:
        r = "; ".join(cleaned)
        return r[:400] if len(r) > 400 else r
    return text[:300] if len(text) > 300 else text


def load_en_def_cache():
    if os.path.exists(EN_DEF_CACHE_FILE):
        try:
            with open(EN_DEF_CACHE_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_en_def_cache(c):
    try:
        with open(EN_DEF_CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump(c, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def get_english_definition(word):
    cache = load_en_def_cache()
    k = word.lower()
    if k in cache and cache[k] is not None:
        return cache[k]
    sd = _get_stardict()
    if sd:
        for v in [word, word.lower(), word.capitalize()]:
            try:
                r = sd.get(v)
                if r:
                    res = _clean_stardict_text(r)
                    if res:
                        cache[k] = res
                        save_en_def_cache(cache)
                        return res
            except Exception:
                pass
    cache[k] = None
    save_en_def_cache(cache)
    return None


# ============ 通用 ============
def get_proxies():
    if PROXY_HTTP or PROXY_HTTPS:
        return {"http": PROXY_HTTP or PROXY_HTTPS, "https": PROXY_HTTPS or PROXY_HTTP}
    return None


def clean_dirs():
    for d in [output_word_cards, IMG_DIR]:
        if os.path.exists(d):
            try:
                shutil.rmtree(d)
                print("deleted dir: " + d)
            except Exception as e:
                print("  warn clean " + d + ": " + str(e))
        os.makedirs(d, exist_ok=True)
    for f in [EN_DEF_CACHE_FILE, IMG_CACHE_FILE]:
        if os.path.exists(f):
            try:
                os.remove(f)
                print("deleted cache: " + f)
            except Exception:
                pass


def load_img_cache():
    if os.path.exists(IMG_CACHE_FILE):
        try:
            with open(IMG_CACHE_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_img_cache(c):
    try:
        with open(IMG_CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump(c, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def wrap_text(text, font, max_width):
    lines, cur = [], ""
    for ch in text:
        t = cur + ch
        if font.getbbox(t)[2] - font.getbbox(t)[0] <= max_width:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines


# ============ CSV 解析（保留备用） ============
def parse_csv_file(filepath):
    words = []
    for enc in ['utf-8-sig', 'utf-8', 'gbk']:
        try:
            with open(filepath, 'r', encoding=enc) as f:
                reader = csv.reader(f)
                for row in reader:
                    if not row:
                        continue
                    word = row[0].strip()
                    if not word or word.lower() in ('word', '单词', ''):
                        continue
                    phonetic = row[1].strip() if len(row) > 1 else ''
                    meaning = row[2].strip() if len(row) > 2 else ''
                    words.append({'word': word, 'phonetic': phonetic, 'meaning': meaning})
            print("csv ok (" + enc + "), " + str(len(words)) + " words loaded")
            break
        except UnicodeDecodeError:
            continue
        except Exception as e:
            print("parse error: " + str(e))
            return []
    return words


# ============ DOCX 解析 ============
def parse_docx_file(filepath):
    try:
        from docx import Document
    except ImportError:
        print("ERROR: python-docx not installed. Run:")
        print("  pip install python-docx")
        sys.exit(1)

    doc = Document(filepath)
    words = []

    for table_idx, table in enumerate(doc.tables):
        if not table.rows:
            continue

        header_row = table.rows[0]
        headers = []
        for cell in header_row.cells:
            headers.append(cell.text.strip().lower())

        col_word = -1
        col_phonetic = -1
        col_meaning = -1

        for idx, h in enumerate(headers):
            if '单词' in h or 'word' in h:
                col_word = idx
            elif '音标' in h or 'phonetic' in h or 'ipa' in h:
                col_phonetic = idx
            elif '释义' in h or '解释' in h or 'meaning' in h or 'definition' in h:
                col_meaning = idx

        if col_word == -1:
            col_word = 1 if len(headers) >= 2 else 0
        if col_phonetic == -1:
            col_phonetic = 2 if len(headers) >= 3 else -1
        if col_meaning == -1:
            col_meaning = 3 if len(headers) >= 4 else -1

        print("  table " + str(table_idx) + " headers: " + str(headers))
        print("  -> word col: " + str(col_word) + ", phonetic col: " + str(col_phonetic) + ", meaning col: " + str(col_meaning))

        for row_idx, row in enumerate(table.rows):
            if row_idx == 0:
                continue
            cells = [cell.text.strip() for cell in row.cells]
            if not cells or len(cells) <= col_word:
                continue

            word = cells[col_word] if col_word < len(cells) else ''
            if not word or word.lower() in ('word', '单词', ''):
                continue

            phonetic = cells[col_phonetic] if col_phonetic >= 0 and col_phonetic < len(cells) else ''
            meaning = cells[col_meaning] if col_meaning >= 0 and col_meaning < len(cells) else ''

            word = word.replace('\n', ' ').strip()
            phonetic = phonetic.replace('\n', ' ').strip()
            meaning = meaning.replace('\n', ' ').strip()

            words.append({'word': word, 'phonetic': phonetic, 'meaning': meaning})

    if words:
        print("docx ok, " + str(len(words)) + " words loaded from " + str(len(doc.tables)) + " table(s)")
    else:
        print("WARNING: no words found in docx. Check table structure.")

    return words


# ============ 下载目录查找 ============
def find_docx_in_downloads():
    downloads = os.path.join(os.path.expanduser("~"), "Downloads")
    if not os.path.exists(downloads):
        return None
    
    candidates = []
    for f in os.listdir(downloads):
        if re.match(r'^[a-zA-Z0-9]{32}\.docx$', f) and not f.startswith('~$'):
            full_path = os.path.join(downloads, f)
            try:
                mtime = os.path.getmtime(full_path)
                candidates.append((full_path, mtime, f))
            except OSError:
                continue
    
    if not candidates:
        return None
    
    candidates.sort(key=lambda x: x[1], reverse=True)
    latest = candidates[0]
    print("  found in Downloads: " + latest[2] + " (mtime: " + time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(latest[1])) + ")")
    return latest[0]


def find_docx_in_dir(directory="."):
    docx_files = []
    for f in os.listdir(directory):
        if f.lower().endswith('.docx') and not f.startswith('~$'):
            docx_files.append(f)
    return docx_files


# ============ 图片 ============
def _is_valid_image(resp):
    return (resp.status_code == 200
            and "image" in resp.headers.get("Content-Type", "").lower()
            and len(resp.content) > 3000)


def _search_pixabay(query):
    try:
        r = requests.get("https://pixabay.com/api/", params={
            "key": PIXABAY_API_KEY, "q": query, "image_type": "photo",
            "orientation": "horizontal", "per_page": 5, "safesearch": "true"
        }, headers=HEADERS, proxies=get_proxies(), timeout=(5, 15))
        if r.status_code == 200:
            for h in r.json().get("hits", []):
                u = h.get("webformatURL") or h.get("largeImageURL")
                if u:
                    return u, "pixabay", h.get("user", "")
    except Exception as e:
        print("  pixabay failed: " + str(e))
    return None


def download_image(word, save_path, img_query=None):
    q = img_query or word
    cache = load_img_cache()
    if word in cache:
        try:
            r = requests.get(cache[word]["url"], headers=HEADERS, proxies=get_proxies(), timeout=(5, 15))
            if _is_valid_image(r):
                with open(save_path, "wb") as f:
                    f.write(r.content)
                return True
        except Exception:
            pass
    res = _search_pixabay(q)
    if res and res[0]:
        try:
            r = requests.get(res[0], headers=HEADERS, proxies=get_proxies(), timeout=(5, 15))
            if _is_valid_image(r):
                with open(save_path, "wb") as f:
                    f.write(r.content)
                cache[word] = {"url": res[0], "src": res[1], "author": res[2], "query": q}
                save_img_cache(cache)
                return True
        except Exception as e:
            print("  download failed: " + str(e))
    return False


def comfy_available():
    try:
        return requests.get(COMFY_URL + "/system_stats", timeout=5).status_code == 200
    except Exception:
        return False


def generate_comfy_image(word, en_definition, save_path):
    if not COMFY_ENABLED or not os.path.exists(COMFY_WORKFLOW) or not comfy_available():
        return False
    try:
        with open(COMFY_WORKFLOW, "r", encoding="utf-8") as f:
            wf = json.load(f)
        short = re.split(r'[,;]', en_definition)[0][:80] if en_definition else ""
        pos = (f"{word}, {short}, educational flashcard illustration, clear single subject, simple style, no text, no letters, no words, no watermark, plain light background, high quality"
               if short else
               f"{word}, educational flashcard illustration, clear single subject, simple style, no text, no letters, no words, no watermark, plain light background, high quality")
        neg = "text, letters, words, watermark, signature, blurry, low quality, deformed, ugly"
        if COMFY_POS_NODE in wf:
            wf[COMFY_POS_NODE]["inputs"][COMFY_POS_FIELD] = pos
        else:
            return False
        if COMFY_NEG_NODE and COMFY_NEG_NODE in wf:
            wf[COMFY_NEG_NODE]["inputs"][COMFY_NEG_FIELD] = neg
        cid = str(uuid.uuid4())
        r = requests.post(COMFY_URL + "/prompt", json={"prompt": wf, "client_id": cid}, timeout=30)
        if r.status_code != 200:
            return False
        pid = r.json().get("prompt_id")
        if not pid:
            return False
        elapsed = 0
        while elapsed < COMFY_TIMEOUT:
            try:
                h = requests.get(COMFY_URL + "/history/" + pid, timeout=10).json()
            except Exception:
                time.sleep(2)
                elapsed += 2
                continue
            if pid in h:
                for node_out in h[pid].get("outputs", {}).values():
                    imgs = node_out.get("images")
                    if imgs:
                        im = imgs[0]
                        vf = COMFY_URL + "/view?filename=%s&subfolder=%s&type=%s" % (
                            im["filename"], im.get("subfolder", ""), im.get("type", "output"))
                        try:
                            img_bytes = requests.get(vf, timeout=30).content
                            if len(img_bytes) > 3000:
                                with open(save_path, "wb") as f:
                                    f.write(img_bytes)
                                return True
                        except Exception:
                            return False
                return False
            time.sleep(2)
            elapsed += 2
    except Exception:
        pass
    return False


def make_local_image(word, save_path):
    w, h = IMG_SIZE
    img = Image.new("RGB", (w, h))
    px = img.load()
    seed = sum(ord(c) for c in word) or 1
    palettes = [(210, 230, 245), (245, 230, 210), (225, 245, 225),
                (240, 220, 245), (220, 245, 240), (245, 245, 210)]
    c1 = palettes[seed % len(palettes)]
    c2 = (255, 255, 255)
    for y in range(h):
        for x in range(w):
            t = (x / w + y / h) / 2
            px[x, y] = (int(c1[0]+(c2[0]-c1[0])*t), int(c1[1]+(c2[1]-c1[1])*t), int(c1[2]+(c2[2]-c1[2])*t))
    d = ImageDraw.Draw(img)
    try:
        fbig = ImageFont.truetype(FONT_PATH_WORD, 40)
    except Exception:
        fbig = ImageFont.load_default()
    d.text((40, 60), word, fill=(40, 60, 90), font=fbig)
    img.save(save_path)


# ============ 词性拆分 ============
def split_meaning_by_pos(meaning):
    if not meaning:
        return []
    pos_pattern = r'(?=(?:(?:n\.|v\.|vt\.|vi\.|adj\.|adv\.|prep\.|conj\.|pron\.|int\.|art\.|num\.|abbr\.|pl\.|sb\.|sth\.|phr\.|inf\.|aux\.|det\.|interj\.)\s*|(?:名词|动词|形容词|副词|介词|连词|代词|感叹词|冠词|数词|短语|不及物|及物|助词)\s*))'
    parts = re.split(pos_pattern, meaning)
    result = []
    for p in parts:
        p = p.strip()
        if p:
            result.append(p)
    return result if result else [meaning]


# ============ 卡片生成 ============
def _draw_phonetic_mixed(draw, phonetic, y, font_ipa, font_cn):
    segments = re.findall(r'[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+|[^\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+', phonetic)
    total_w = 0
    seg_info = []
    for seg in segments:
        if re.search(r'[\u4e00-\u9fff]', seg):
            fw = font_cn
        else:
            fw = font_ipa
        bbox = fw.getbbox(seg)
        w = bbox[2] - bbox[0]
        seg_info.append((seg, fw, w))
        total_w += w
    x = 400 - total_w // 2
    for seg, fw, w in seg_info:
        draw.text((x, y), seg, fill='#7f8c8d', font=fw)
        x += w


def generate_card(word, phonetic, meaning, image_path=None, en_definition=None):
    card = Image.new('RGB', CARD_SIZE, 'white')
    draw = ImageDraw.Draw(card)
    try:
        font_word = ImageFont.truetype(FONT_PATH_WORD, FONT_SIZE_WORD)
        font_phonetic = ImageFont.truetype(FONT_PATH_PHONETIC, FONT_SIZE_PHONETIC)
        font_phonetic_cn = ImageFont.truetype(FONT_PATH_PHONETIC_CN, FONT_SIZE_PHONETIC)
        font_meaning = ImageFont.truetype(FONT_PATH_MEANING, FONT_SIZE_MEANING)
        font_en_def = ImageFont.truetype(FONT_PATH_MEANING, FONT_SIZE_EN_DEF)
    except IOError:
        font_word = font_phonetic = font_phonetic_cn = font_meaning = font_en_def = ImageFont.load_default()

    if image_path and os.path.exists(image_path):
        try:
            img = Image.open(image_path).convert('RGB').resize(IMG_SIZE)
            card.paste(img, (0, 0))
        except Exception:
            pass

    if en_definition:
        max_en_width = CARD_SIZE[0] - 2 * TEXT_MARGIN
        en_lines = wrap_text(en_definition, font_en_def, max_en_width)
        en_y = Y_EN_DEF
        for idx, line in enumerate(en_lines):
            if idx >= 4:
                draw.text((TEXT_MARGIN, en_y), line.rstrip('.') + '...', fill='#95a5a6', font=font_en_def)
                break
            draw.text((TEXT_MARGIN, en_y), line, fill='#95a5a6', font=font_en_def)
            bbox = font_en_def.getbbox(line)
            en_y += (bbox[3] - bbox[1]) + 3

    bbox = font_word.getbbox(word)
    draw.text((400 - (bbox[2]-bbox[0])//2, Y_WORD), word, fill='#2c3e50', font=font_word)

    if phonetic:
        _draw_phonetic_mixed(draw, phonetic, Y_PHONETIC, font_phonetic, font_phonetic_cn)

    if meaning:
        pos_lines = split_meaning_by_pos(meaning)
        max_text_width = CARD_SIZE[0] - 2 * TEXT_MARGIN
        y = Y_MEANING
        for idx, pos_line in enumerate(pos_lines):
            if idx >= 5:
                break
            lines = wrap_text(pos_line, font_meaning, max_text_width)
            for line_idx, line in enumerate(lines):
                if line_idx == 0:
                    draw.text((TEXT_MARGIN, y), line, fill='#34495e', font=font_meaning)
                else:
                    draw.text((TEXT_MARGIN + 24, y), line, fill='#34495e', font=font_meaning)
                bbox = font_meaning.getbbox(line)
                y += (bbox[3] - bbox[1]) + 4
                if y > CARD_SIZE[1] - 15:
                    break
            if y > CARD_SIZE[1] - 15:
                break

    safe_name = ''.join(c for c in word if c.isalnum() or c in ('_', '-'))
    card_path = os.path.join(output_word_cards, safe_name + ".png")
    card.save(card_path, 'PNG', quality=95)
    print("  card done: " + card_path)


# ============ Main ============
def main():
    for d in [output_word_cards, IMG_DIR]:
        os.makedirs(d, exist_ok=True)
    print("output dirs ready (no cleanup)")

    words = []

    # 下载目录中32位字母数字命名的 docx（最新的）
    dl_docx = find_docx_in_downloads()
    if dl_docx:
        choice = input(
            "Found docx:\n  " + dl_docx +
            "\nUse this file? (Y/n): "
        ).strip().lower()
        if choice in ('n', 'no'):
            sys.exit("Aborted by user.")
        print("reading docx from Downloads: " + dl_docx)
        words = parse_docx_file(dl_docx)
    
    if not words:
        sys.exit("ERROR: no docx found in ~/Downloads/ matching 32-char alphanumeric filename")

    # ---- 诊断：检查重复和文件名冲突 ----
    word_list = [item['word'] for item in words]
    print("  words after parse: " + str(len(word_list)))
    
    seen = set()
    dups = []
    for w in word_list:
        if w.lower() in seen:
            dups.append(w)
        seen.add(w.lower())
    if dups:
        print("  DUPLICATE words found (" + str(len(dups)) + "): " + str(set(dups)))
    
    safe_names = {}
    for item in words:
        safe = ''.join(c for c in item['word'] if c.isalnum() or c in ('_', '-'))
        if safe in safe_names:
            print("  FILENAME COLLISION: '" + safe_names[safe] + "' and '" + item['word'] + "' -> both become '" + safe + ".png'")
        safe_names[safe] = item['word']
    
    print("  unique safe_names: " + str(len(safe_names)))
    # ---- 诊断结束 ----

    print("StarDict EN: " + ("OK" if _get_stardict() else "NOT LOADED"))
    print("Total words: " + str(len(words)) + "\n")

    # ---- 清理不在 docx 中的旧卡片 ----
    valid_files = set()
    for item in words:
        safe = ''.join(c for c in item['word'] if c.isalnum() or c in ('_', '-'))
        valid_files.add(safe + ".png")
    
    if os.path.exists(output_word_cards):
        removed_count = 0
        for existing in os.listdir(output_word_cards):
            if existing.lower().endswith('.png') and existing not in valid_files:
                try:
                    os.remove(os.path.join(output_word_cards, existing))
                    removed_count += 1
                    print("  removed stale card: " + existing)
                except Exception as e:
                    print("  warn: failed to remove " + existing + ": " + str(e))
        if removed_count > 0:
            print("  cleaned " + str(removed_count) + " stale card(s)")
        else:
            print("  no stale cards to clean")
    # ---- 清理结束 ----

    print("generating cards...\n")
    skipped = 0
    generated = 0
    for i, item in enumerate(words):
        word = item['word']
        phonetic = item['phonetic']
        meaning = item['meaning']

        safe = ''.join(c for c in word if c.isalnum() or c in ('_', '-'))
        card_path = os.path.join(output_word_cards, safe + ".png")

        if os.path.exists(card_path):
            skipped += 1
            print("[" + str(i+1) + "/" + str(len(words)) + "] " + word + " -> SKIP (already exists)")
            continue

        print("[" + str(i+1) + "/" + str(len(words)) + "] " + word)

        en_def = get_english_definition(word)
        if en_def:
            print("  EN: " + en_def[:80])

        img_path = os.path.join(IMG_DIR, safe + ".jpg")
        if not os.path.exists(img_path):
            q = IMG_QUERY_OVERRIDE.get(word.lower(), word)
            ok = download_image(word, img_path, img_query=q)
            if not ok:
                ok = generate_comfy_image(word, en_def, img_path)
            if not ok:
                make_local_image(word, img_path)

        img_for_card = img_path if os.path.exists(img_path) else None
        generate_card(word, phonetic, meaning, img_for_card, en_def)
        generated += 1

    print("\n===== DONE =====")
    print("Generated: " + str(generated) + " | Skipped: " + str(skipped))
    print("Cards dir: " + os.path.abspath(output_word_cards))


if __name__ == '__main__':
    main()