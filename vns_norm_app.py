# =============================================================================
# VNS-NORM: Trợ lý Chuẩn hóa Tiếng Việt
# Dựa trên nghiên cứu của Nhóm 4 - Trường Đại học Gia Định
# Môn: Lập trình Python | GVHD: Lý Quang Vinh
# =============================================================================
# Cấu trúc code:
#   - Phần 1: VNSNorm (Core Logic) - Toàn bộ xử lý chuỗi
#   - Phần 2: VNSNormApp (GUI)     - Giao diện người dùng
# =============================================================================

import re
import json
import os
import customtkinter as ctk
from tkinter import messagebox
from difflib import SequenceMatcher
try:
    from pyvi import ViTokenizer, ViPosTagger
except ImportError:
    ViTokenizer = None
    ViPosTagger = None


# =============================================================================
# PHẦN 1: CORE LOGIC - Lớp xử lý văn bản VNS-NORM
# =============================================================================

class VNSNorm:
    """
    Lớp chính của hệ thống VNS-NORM (Vietnamese Text Normalization System).

    Chứa toàn bộ các phương thức xử lý và chuẩn hóa văn bản tiếng Việt.
    Luồng xử lý theo đúng thứ tự:
        1. Xóa ký tự lặp (De-elongation)
        2. Chuẩn hóa khoảng trắng
        3. Chuẩn hóa viết tắt (Abbreviation Expansion)
    """

    DEFAULT_ABBREVIATIONS = {}

    def __init__(self, dict_path: str = None):
        """
        Khởi tạo đối tượng VNSNorm.

        Args:
            dict_path (str, optional): Đường dẫn tới file JSON chứa từ điển viết tắt.
        """
        self.abbreviation_dict = self._load_dictionary(dict_path)
        
        # --- Quy tắc dựa trên ngữ cảnh (Context Rules) ---
        self.context_rules = {
            "bt": {
                "pre_words": ["làm", "xong", "chữa", "giao", "giải", "đưa", "về"],
                "post_words": ["nhà", "tập"],
                "meaning_if_match": "bài tập",
                "default": "biết"
            },
            "đc": {
                "pre_words": ["tại", "ở", "đến", "số"],
                "meaning_if_match": "địa chỉ",
                "default": "được"
            }
        }

        # Biên dịch sẵn Regex pattern
        self._elongation_pattern = re.compile(r'([a-zàáâãèéêìíòóôõùúăđĩũơưạảấầẩẫậắằẳẵặẹẻẽềềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵýỷỹ])\1{2,}', re.IGNORECASE | re.UNICODE)
        self._whitespace_pattern = re.compile(r'[ \t]+')
        self._multiline_pattern = re.compile(r'\n{3,}')
        self._repeated_chars_pattern = re.compile(r'([a-zàáâãèéêìíòóôõùúăđĩũơưạảấầẩẫậắằẳẵặẹẻẽềềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵýỷỹ])\1{1,}', re.IGNORECASE | re.UNICODE)
        self._word_with_repetition_pattern = re.compile(r'\b\w*([a-zàáâãèéêìíòóôõùúăđĩũơưạảấầẩẫậắằẳẵặẹẻẽềềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵýỷỹ])\1+\w*\b', re.IGNORECASE | re.UNICODE)

    def _load_dictionary(self, dict_path: str) -> dict:
        """Nạp từ điển viết tắt từ file JSON dạng phân nhóm."""
        if dict_path and os.path.exists(dict_path):
            try:
                with open(dict_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                merged_dict = {}
                for key, value in data.items():
                    if key != "_meta" and isinstance(value, dict):
                        merged_dict.update(value)

                return {**self.DEFAULT_ABBREVIATIONS, **merged_dict}

            except Exception as e:
                print(f"Lỗi nạp từ điển: {e}")
                return dict(self.DEFAULT_ABBREVIATIONS)
        
        return dict(self.DEFAULT_ABBREVIATIONS)

    # =========================================================================
    # CÁC PHƯƠNG THỨC XỬ LÝ ĐƠN LẺ
    # =========================================================================

    def levenshtein_distance(self, word1: str, word2: str) -> int:
        m, n = len(word1), len(word2)
        dp = [[0] * (n + 1) for _ in range(m + 1)]
        for i in range(m + 1): dp[i][0] = i
        for j in range(n + 1): dp[0][j] = j
        for i in range(1, m + 1):
            for j in range(1, n + 1):
                if word1[i - 1] == word2[j - 1]:
                    dp[i][j] = dp[i - 1][j - 1]
                else:
                    dp[i][j] = 1 + min(dp[i - 1][j], dp[i][j - 1], dp[i - 1][j - 1])
        return dp[m][n]

    def find_similar_word(self, word: str, max_distance: int = 2) -> str:
        word_lower = word.lower()
        if word_lower in self.abbreviation_dict: return self.abbreviation_dict[word_lower]
        best_match = None
        best_distance = max_distance + 1
        for dict_word in self.abbreviation_dict.keys():
            if abs(len(word_lower) - len(dict_word)) > max_distance: continue
            distance = self.levenshtein_distance(word_lower, dict_word)
            if distance <= max_distance and distance < best_distance:
                best_distance = distance
                best_match = dict_word
        if best_match is not None: return self.abbreviation_dict[best_match]
        return word

    def detect_elongated_words(self, text: str) -> list:
        elongated_words = []
        matches = self._word_with_repetition_pattern.finditer(text)
        for match in matches:
            word = match.group()
            if word not in elongated_words: elongated_words.append(word)
        return elongated_words

    def get_repeated_char_info(self, word: str) -> dict:
        match = self._repeated_chars_pattern.search(word)
        if match:
            repeated_char = match.group(1)
            count = len(match.group()) - 1
            position = match.start()
            return {'char': repeated_char, 'count': count, 'position': position, 'matched': match.group()}
        return {}

    def remove_elongation(self, text: str) -> str:
        return self._elongation_pattern.sub(r'\1', text)

    def normalize_whitespace(self, text: str) -> str:
        text = self._whitespace_pattern.sub(' ', text)
        text = self._multiline_pattern.sub('\n\n', text)
        lines = [line.strip() for line in text.split('\n')]
        return '\n'.join(lines)

    def _get_clean_word(self, word: str):
        """
        Hàm hỗ trợ bóc tách dấu câu để lấy từ gốc.
        (Đã tích hợp tối ưu Regex từ bản _.py)
        """
        match = re.match(r'^([^\w\s]*)(.*?)([^\w\s]*)$', word, re.UNICODE)
        if match:
            return match.groups() # Trả về (prefix, clean_word, suffix)
        return '', word, ''

    def expand_abbreviations(self, text: str) -> str:
        """Chuẩn hóa viết tắt nâng cao dựa trên ngữ cảnh."""
        result_lines = []
        for line in text.split('\n'):
            words = line.split(' ')
            expanded_words = []
            
            for i in range(len(words)):
                word = words[i]
                if not word:
                    expanded_words.append(word)
                    continue

                # Đã sử dụng _get_clean_word (Regex mới) ở đây
                prefix, clean_word, suffix = self._get_clean_word(word)
                if not clean_word:
                    expanded_words.append(word)
                    continue

                lookup_key = clean_word.lower()
                expanded = None

                # Bước 1: Kiểm tra quy tắc ngữ cảnh (Context Rules)
                if lookup_key in self.context_rules:
                    rule = self.context_rules[lookup_key]
                    is_match = False
                    
                    if i > 0:
                        _, prev_word, _ = self._get_clean_word(words[i-1])
                        if prev_word.lower() in rule.get("pre_words", []): is_match = True
                    
                    if not is_match and i < len(words) - 1:
                        _, next_word, _ = self._get_clean_word(words[i+1])
                        if next_word.lower() in rule.get("post_words", []): is_match = True
                    
                    if is_match: expanded = rule["meaning_if_match"]
                    else: expanded = rule["default"]

                # Bước 2: Tra từ điển bình thường
                if expanded is None:
                    if lookup_key in self.abbreviation_dict:
                        expanded = self.abbreviation_dict[lookup_key]
                    else:
                        expanded = clean_word

                # Bước 3: Khôi phục định dạng viết hoa
                if clean_word.istitle():
                    expanded = expanded.capitalize()
                elif clean_word.isupper():
                    expanded = expanded.upper()
                
                expanded_words.append(prefix + expanded + suffix)

            result_lines.append(' '.join(expanded_words))
        return '\n'.join(result_lines)

    def restore_diacritics(self, text: str) -> str:
        if ViTokenizer is None: return text
        try:
            return ViTokenizer.tokenize(text)
        except Exception as e:
            print(f"Lỗi khôi phục dấu: {e}")
            return text

    # =========================================================================
    # PHƯƠNG THỨC CHUẨN HÓA CHÍNH - Kết hợp tất cả bước theo đúng thứ tự
    # =========================================================================

    def normalize(self, text: str) -> str:
        if not text or not text.strip():
            return ""

        result = self.remove_elongation(text)
        result = self.normalize_whitespace(result)
        result = self.expand_abbreviations(result)

        return result

    def get_statistics(self, original: str, normalized: str) -> dict:
        orig_words = len(original.split())
        norm_words = len(normalized.split())
        orig_chars = len(original)
        norm_chars = len(normalized)
        elongated_words = self.detect_elongated_words(original)

        return {
            "orig_chars":        orig_chars,
            "norm_chars":        norm_chars,
            "orig_words":        orig_words,
            "norm_words":        norm_words,
            "char_change":       orig_chars - norm_chars,
            "elongated_found":   len(elongated_words),
            "elongated_words":   elongated_words,
        }

    def get_detailed_analysis(self, text: str) -> dict:
        analysis = {
            "total_words": len(text.split()),
            "total_chars": len(text),
            "elongated_words": [],
            "potentially_abbreviations": [],
        }
        
        elongated = self.detect_elongated_words(text)
        for word in elongated:
            info = self.get_repeated_char_info(word)
            if info:
                analysis["elongated_words"].append({
                    "word": word,
                    "repeated_char": info.get('char'),
                    "repeat_count": info.get('count'),
                    "position": info.get('position')
                })
        
        words = text.lower().split()
        for word in words:
            clean_word = ''.join(c for c in word if c.isalnum())
            if 1 < len(clean_word) <= 4:
                if clean_word in self.abbreviation_dict:
                    analysis["potentially_abbreviations"].append({
                        "word": clean_word,
                        "expanded": self.abbreviation_dict[clean_word],
                        "type": "exact_match"
                    })
                else:
                    similar = self.find_similar_word(clean_word, max_distance=1)
                    if similar != clean_word:
                        analysis["potentially_abbreviations"].append({
                            "word": clean_word,
                            "expanded": similar,
                            "type": "levenshtein_match"
                        })
        return analysis


# =============================================================================
# PHẦN 2: GUI - Lớp giao diện người dùng VNSNormApp
# =============================================================================

class VNSNormApp(ctk.CTk):
    APP_TITLE       = "VNS-NORM — Trợ lý Chuẩn hóa Tiếng Việt"
    WINDOW_SIZE     = "1100x700"
    WINDOW_MIN_W    = 800
    WINDOW_MIN_H    = 550

    COLOR_PRIMARY   = "#2B7FDD"
    COLOR_DANGER    = "#E05252"
    COLOR_SUCCESS   = "#27AE60"
    COLOR_BG_DARK   = "#1A1A2E"
    COLOR_CARD      = "#16213E"
    COLOR_TEXT_BOX  = "#0F3460"
    COLOR_LABEL     = "#A8C0DD"

    def __init__(self, norm_engine: VNSNorm):
        super().__init__()
        self.norm_engine = norm_engine
        self.title(self.APP_TITLE)
        self.geometry(self.WINDOW_SIZE)
        self.minsize(self.WINDOW_MIN_W, self.WINDOW_MIN_H)

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.configure(fg_color=self.COLOR_BG_DARK)
        self._build_ui()

    def _build_ui(self):
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=0)
        self.grid_rowconfigure(3, weight=0)
        self.grid_columnconfigure(0, weight=1)

        self._build_header()
        self._build_main_content()
        self._build_buttons()
        self._build_footer()

    def _build_header(self):
        header_frame = ctk.CTkFrame(self, fg_color=self.COLOR_CARD, corner_radius=0)
        header_frame.grid(row=0, column=0, sticky="ew", padx=0, pady=0)
        header_frame.grid_columnconfigure(0, weight=1)

        title_label = ctk.CTkLabel(header_frame, text="⚡  VNS-NORM — Chuẩn Hóa Văn Bản Tiếng Việt", font=ctk.CTkFont(family="Arial", size=22, weight="bold"), text_color="#FFFFFF")
        title_label.grid(row=0, column=0, padx=30, pady=(18, 4), sticky="w")

        tagline_label = ctk.CTkLabel(header_frame, text="Vietnamese Text Normalization System  ·  Nhóm 4 - ĐH Gia Định  ·  GVHD: Lý Quang Vinh", font=ctk.CTkFont(family="Arial", size=11), text_color=self.COLOR_LABEL)
        tagline_label.grid(row=1, column=0, padx=30, pady=(0, 14), sticky="w")

    def _build_main_content(self):
        content_frame = ctk.CTkFrame(self, fg_color="transparent")
        content_frame.grid(row=1, column=0, sticky="nsew", padx=16, pady=10)

        content_frame.grid_columnconfigure(0, weight=1)
        content_frame.grid_columnconfigure(1, weight=0)
        content_frame.grid_columnconfigure(2, weight=1)
        content_frame.grid_rowconfigure(1, weight=1)

        left_label = ctk.CTkLabel(content_frame, text="📝   Văn bản thô (Nhập vào)", font=ctk.CTkFont(family="Arial", size=13, weight="bold"), text_color=self.COLOR_LABEL)
        left_label.grid(row=0, column=0, sticky="w", padx=(4, 0), pady=(4, 6))

        self.input_textbox = ctk.CTkTextbox(content_frame, font=ctk.CTkFont(family="Consolas", size=13), fg_color=self.COLOR_TEXT_BOX, text_color="#E8F4FD", border_color="#2B4F7A", border_width=1, corner_radius=10, wrap="word", scrollbar_button_color="#2B7FDD", scrollbar_button_hover_color="#1A6ABF")
        self.input_textbox.grid(row=1, column=0, sticky="nsew", padx=(4, 8))

        self._set_placeholder(self.input_textbox, "Nhập văn bản tiếng Việt cần chuẩn hóa vào đây...\n\nVí dụ:\n  ko đc nha mn ơi, tui hok bít lm vc này đâu\n  vui quáaaa, tuyệt vờiiiiii vs ae\n  xin   chào    bạn   ơi!!!")

        divider = ctk.CTkFrame(content_frame, width=2, fg_color="#2B4F7A", corner_radius=2)
        divider.grid(row=0, column=1, rowspan=2, sticky="ns", padx=4, pady=4)

        right_label = ctk.CTkLabel(content_frame, text="✅   Văn bản đã chuẩn hóa (Kết quả)", font=ctk.CTkFont(family="Arial", size=13, weight="bold"), text_color="#5BBFAD")
        right_label.grid(row=0, column=2, sticky="w", padx=(8, 4), pady=(4, 6))

        self.output_textbox = ctk.CTkTextbox(content_frame, font=ctk.CTkFont(family="Consolas", size=13), fg_color="#0A2A1E", text_color="#A8FFDA", border_color="#1E5440", border_width=1, corner_radius=10, wrap="word", state="disabled", scrollbar_button_color="#27AE60", scrollbar_button_hover_color="#1E8449")
        self.output_textbox.grid(row=1, column=2, sticky="nsew", padx=(8, 4))

    def _build_buttons(self):
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.grid(row=2, column=0, pady=14)

        self.btn_normalize = ctk.CTkButton(btn_frame, text="⚡  Chuẩn hóa", command=self._on_normalize, font=ctk.CTkFont(family="Arial", size=14, weight="bold"), fg_color=self.COLOR_PRIMARY, hover_color="#1A6ABF", text_color="#FFFFFF", corner_radius=8, height=42, width=160)
        self.btn_normalize.grid(row=0, column=0, padx=10)

        self.btn_clear = ctk.CTkButton(btn_frame, text="🗑  Xóa nội dung", command=self._on_clear, font=ctk.CTkFont(family="Arial", size=13), fg_color=self.COLOR_DANGER, hover_color="#C0392B", text_color="#FFFFFF", corner_radius=8, height=42, width=155)
        self.btn_clear.grid(row=0, column=1, padx=10)

        self.btn_copy = ctk.CTkButton(btn_frame, text="📋  Copy kết quả", command=self._on_copy, font=ctk.CTkFont(family="Arial", size=13), fg_color=self.COLOR_SUCCESS, hover_color="#1E8449", text_color="#FFFFFF", corner_radius=8, height=42, width=155)
        self.btn_copy.grid(row=0, column=2, padx=10)

    def _build_footer(self):
        footer_frame = ctk.CTkFrame(self, fg_color=self.COLOR_CARD, corner_radius=0, height=34)
        footer_frame.grid(row=3, column=0, sticky="ew")
        footer_frame.grid_propagate(False)
        footer_frame.grid_columnconfigure(0, weight=1)

        self.status_label = ctk.CTkLabel(footer_frame, text="💡  Nhập văn bản vào ô bên trái, sau đó nhấn nút \"Chuẩn hóa\" để bắt đầu.", font=ctk.CTkFont(family="Arial", size=11), text_color=self.COLOR_LABEL, anchor="w")
        self.status_label.grid(row=0, column=0, padx=16, pady=6, sticky="w")

        ver_label = ctk.CTkLabel(footer_frame, text="VNS-NORM v1.0  |  Nhóm 4", font=ctk.CTkFont(family="Arial", size=10), text_color="#4A6A8A")
        ver_label.grid(row=0, column=1, padx=16, pady=6, sticky="e")

    def _on_normalize(self):
        raw_text = self.input_textbox.get("1.0", "end-1c")
        if not raw_text.strip():
            self._update_status("⚠️  Vui lòng nhập văn bản trước khi chuẩn hóa.", color="#E0A050")
            return

        normalized_text = self.norm_engine.normalize(raw_text)

        self.output_textbox.configure(state="normal")
        self.output_textbox.delete("1.0", "end")
        self.output_textbox.insert("1.0", normalized_text)
        self.output_textbox.configure(state="disabled")

        stats = self.norm_engine.get_statistics(raw_text, normalized_text)
        status_msg = f"✅  Chuẩn hóa thành công!  |  Ký tự: {stats['orig_chars']} → {stats['norm_chars']}  |  Từ: {stats['orig_words']} → {stats['norm_words']}  |  Giảm {stats['char_change']} ký tự"
        self._update_status(status_msg, color="#5BBFAD")

    def _on_clear(self):
        self.input_textbox.delete("1.0", "end")
        self.output_textbox.configure(state="normal")
        self.output_textbox.delete("1.0", "end")
        self.output_textbox.configure(state="disabled")
        self._update_status("🗑  Đã xóa toàn bộ nội dung.", color=self.COLOR_LABEL)

    def _on_copy(self):
        self.output_textbox.configure(state="normal")
        result_text = self.output_textbox.get("1.0", "end-1c")
        self.output_textbox.configure(state="disabled")

        if not result_text.strip():
            self._update_status("⚠️  Chưa có kết quả để copy. Hãy chuẩn hóa trước!", color="#E0A050")
            return

        self.clipboard_clear()
        self.clipboard_append(result_text)
        self.update()
        self._update_status(f"📋  Đã copy {len(result_text)} ký tự vào clipboard!", color="#A8FFDA")

    def _update_status(self, message: str, color: str = None):
        self.status_label.configure(text=message, text_color=color if color else self.COLOR_LABEL)

    def _set_placeholder(self, textbox: ctk.CTkTextbox, placeholder: str):
        textbox.insert("1.0", placeholder)
        textbox.configure(text_color="#4A6A8A")

        def on_focus_in(event):
            if textbox.get("1.0", "end-1c") == placeholder:
                textbox.delete("1.0", "end")
                textbox.configure(text_color="#E8F4FD")

        def on_focus_out(event):
            if not textbox.get("1.0", "end-1c").strip():
                textbox.insert("1.0", placeholder)
                textbox.configure(text_color="#4A6A8A")

        textbox.bind("<FocusIn>", on_focus_in)
        textbox.bind("<FocusOut>", on_focus_out)

# =============================================================================
# ĐIỂM KHỞI CHẠY CHƯƠNG TRÌNH (Entry Point)
# =============================================================================

def main():
    base_path = os.path.dirname(__file__)
    dict_file = os.path.join(base_path, "dictionary.json")
    
    norm_engine = VNSNorm(dict_path=dict_file)
    app = VNSNormApp(norm_engine=norm_engine)
    app.mainloop()

if __name__ == "__main__":
    main()