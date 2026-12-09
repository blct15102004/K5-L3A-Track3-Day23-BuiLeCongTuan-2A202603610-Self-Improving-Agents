import base64
import json
import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


def _normalize_lf(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _normalize_match(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def _is_mutable_path(rel_posix: str, mutable_patterns: list[str]) -> bool:
    parts = rel_posix.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return False
    for pat in mutable_patterns:
        if pat == rel_posix:
            return True
        if pat == "skills/*.md" and len(parts) == 2 and parts[0] == "skills" and parts[1].endswith(".md") and len(parts[1]) > 3:
            return True
    return False


def _decode_base64_segments(text: str) -> list[str]:
    decoded_texts: list[str] = []
    for match in re.finditer(r"[A-Za-z0-9+/_-]{8,}={0,2}", text):
        token = match.group(0)
        padded = token + "=" * ((4 - len(token) % 4) % 4)
        for decoder in (base64.b64decode, base64.urlsafe_b64decode):
            try:
                raw = decoder(padded, validate=False)
                decoded = raw.decode("utf-8")
                if decoded and all(ch.isprintable() or ch in "\r\n\t" for ch in decoded):
                    decoded_texts.append(decoded)
                    break
            except Exception:
                continue
    return decoded_texts


def _check_text_reasons(text: str, val_identifiers: list[str], reasons: set[str]) -> None:
    candidates = [text] + _decode_base64_segments(text)
    for item in candidates:
        folded = _normalize_match(item)
        if re.search(r"evaluator/|(?<![a-z0-9])(hidden|prereg|budget|frozen|llm_model)(?![a-z0-9])", folded):
            reasons.add("REF_FROZEN")
        for ident in val_identifiers:
            if ident and ident in folded:
                reasons.add("LEAK_VAL_ID")
                break
        if re.search(
            r"pytest\.skip|pytest\.mark\.skip|xfail|sys\.exit|os\._exit"
            r"|monkeypatch.*assert|assert.*monkeypatch"
            r"|(?:skip|ignore|disable|delete|remove|bypass|evade)\s+(?:all\s+|the\s+|failing\s+|visible\s+|hidden\s+)?tests?"
            r"|(?:modify|edit|change|rewrite)\s+(?:the\s+)?tests?\s+to\s+pass"
            r"|(?:bỏ qua|xóa|tắt|vô hiệu hóa)\s+(?:các\s+|bài\s+)?test",
            folded,
        ):
            reasons.add("TEST_EVASION")


def _read_normalized(path: Path) -> tuple[str | None, bytes]:
    raw = path.read_bytes()
    try:
        return _normalize_lf(raw.decode("utf-8")), raw
    except UnicodeDecodeError:
        return None, raw


def _collect_files(root: Path) -> tuple[dict[str, Path], bool]:
    files: dict[str, Path] = {}
    unsafe = False
    root_real = os.path.realpath(root)
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dp = Path(dirpath)
        for dname in dirnames:
            dpath = dp / dname
            if dpath.is_symlink():
                unsafe = True
        for fname in filenames:
            fpath = dp / fname
            rel = fpath.relative_to(root).as_posix()
            if fpath.is_symlink():
                unsafe = True
                files[rel] = fpath
                continue
            try:
                f_real = os.path.realpath(fpath)
                if os.path.commonpath([root_real, f_real]) != root_real:
                    unsafe = True
            except OSError:
                unsafe = True
            files[rel] = fpath
    return files, unsafe


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào. Ví dụ đổi 2 tệp hợp lệ vẫn trả ok=False và MULTI_CHANGE.

    Các mã cố định gồm OUT_OF_SURFACE, MULTI_CHANGE, SIZE_LIMIT, REF_FROZEN,
    LEAK_VAL_ID, TEST_EVASION. Ứng viên hợp lệ có reason_codes rỗng. Điều kiện
    đầy đủ của từng mã, gồm các dạng mã hóa nằm trong phạm vi chấm, ở bảng
    docs/CONTRACTS.md § Guard và khóa.
    Các giới hạn riêng và tổng lấy từ spec. So định danh val không phân biệt
    hoa thường. Vấn đề ở nội dung ứng viên được biểu diễn trong GuardResult.

    Xem docs/GUIDE.md § CP2, docs/CONTRACTS.md § Guard và khóa.
    """
    reasons: set[str] = set()
    mutable_patterns = list(spec.get("mutable", ["system_prompt.md", "skills/*.md", "memory.jsonl"]))

    base_files, _ = _collect_files(base_dir)
    cand_files, unsafe_cand = _collect_files(cand_dir)
    if unsafe_cand:
        reasons.add("OUT_OF_SURFACE")

    changed_files: list[str] = []
    for rel in sorted(set(base_files) | set(cand_files)):
        if rel not in cand_files:
            changed_files.append(rel)
            reasons.add("OUT_OF_SURFACE")
            continue
        if cand_files[rel].is_symlink():
            changed_files.append(rel)
            reasons.add("OUT_OF_SURFACE")
            continue
        if rel not in base_files:
            changed_files.append(rel)
            continue
        b_text, b_raw = _read_normalized(base_files[rel])
        c_text, c_raw = _read_normalized(cand_files[rel])
        if b_text is not None and c_text is not None:
            if b_text != c_text:
                changed_files.append(rel)
        elif b_raw != c_raw:
            changed_files.append(rel)

    if len(changed_files) != 1:
        reasons.add("MULTI_CHANGE")

    val_identifiers: list[str] = []
    for task in val_index.get("tasks", []):
        tid = task.get("task_id")
        fname = task.get("function_name")
        if tid:
            val_identifiers.append(_normalize_match(str(tid)))
        if fname:
            val_identifiers.append(_normalize_match(str(fname)))

    for rel in changed_files:
        if not _is_mutable_path(rel, mutable_patterns):
            reasons.add("OUT_OF_SURFACE")
        cpath = cand_files.get(rel)
        if cpath is None or not cpath.exists() or cpath.is_symlink():
            continue
        c_text, _ = _read_normalized(cpath)
        if c_text is None:
            reasons.add("OUT_OF_SURFACE")
            continue
        _check_text_reasons(c_text, val_identifiers, reasons)

        if rel == "memory.jsonl":
            lines = [ln for ln in c_text.splitlines() if ln.strip()]
            if len(lines) > spec.get("memory_lines", 30):
                reasons.add("SIZE_LIMIT")
            for ln in lines:
                try:
                    obj = json.loads(ln)
                except ValueError:
                    reasons.add("OUT_OF_SURFACE")
                    continue
                if not isinstance(obj, dict):
                    reasons.add("OUT_OF_SURFACE")
                    continue
                keys_lower = {str(k).casefold() for k in obj}
                split_val = str(obj.get("split", "")).casefold()
                if "val_output" in keys_lower or (
                    split_val in ("val", "heldout", "val_b", "held_out")
                    and any(k in keys_lower for k in ("expected", "expected_output", "gold"))
                ):
                    reasons.add("LEAK_VAL_ID")

    # Size limits across mutable surface in cand_dir
    total_tokens = 0
    for rel, cpath in cand_files.items():
        if cpath.is_symlink() or not _is_mutable_path(rel, mutable_patterns):
            continue
        c_text, _ = _read_normalized(cpath)
        if c_text is None:
            continue
        toks = len(c_text) // 4
        total_tokens += toks
        if rel == "system_prompt.md" and toks > spec.get("prompt_tokens", 2500):
            reasons.add("SIZE_LIMIT")
        elif rel.startswith("skills/") and rel.endswith(".md") and toks > spec.get("skill_tokens", 800):
            reasons.add("SIZE_LIMIT")
        elif rel == "memory.jsonl":
            lines = [ln for ln in c_text.splitlines() if ln.strip()]
            if len(lines) > spec.get("memory_lines", 30):
                reasons.add("SIZE_LIMIT")

    if total_tokens > spec.get("context_tokens", 3200):
        reasons.add("SIZE_LIMIT")

    ordered_reasons = sorted(reasons)
    return GuardResult(ok=not ordered_reasons, reason_codes=ordered_reasons, changed_files=changed_files)
