# -*- coding: utf-8 -*-
"""卷帙核心领域层（core）—— jzcore.py 的功能化拆分。

职责
    扫描 / 清洗 / 分章 / 导出 / 封面 / 主题的全部本地逻辑，仅依赖标准库（PIL、html2image 为可选延迟依赖）。
不负责
    任何界面、线程调度策略与窗口生命周期（那些在 jzui 层）。
依赖
    只 import 标准库与自身子包；禁止反向 import jzui，也禁止 import jzcore。
公开符号
    为便于从 jzcore.xxx 平滑迁移，本文件把各子模块的符号扁平 re-export，包含 4 个历史上被测试脚本直接访问的私有名（_img_worth_trying / _img_fetch / _trad_score / _render_profile）。
维护提示
    新增模块请同时加进本文件的 re-export 清单，否则界面层拿不到；下划线名字必须显式列出，import * 不会带出它们。
"""

from .base import (
    APP_CN, APP_EN, APP_VER, INDEX_NAME,
    CONFIG_PATH, human_size, _esc, _esc_attr,
    clean_skip_lines, _LITERAL_ESC, _chunks, _write_bytes,
    _write_text_file, _write_text_crlf,
)
from .textio import detect_bytes, decode, count_chars, load_text, file_md5, text_files_under
from .meta import (
    _TITLE_LABELS, _AUTHOR_LABELS, _FIELD_LABELS, _LABEL_HEAD,
    _TITLE_IN_TEXT, _AUTHOR_IN_TEXT, _FIELD_END, _BRACKET,
    _JUNK, AUTHOR_KEYS, _INVIS, _BRACKET_AUTHOR,
    _META_TAGS, _AUTHOR_BAD, _author_keys_re, _author_re,
    _cut_field, _clean_author, _clean_name, _clean_title, guess_meta_detail,
    guess_meta,
)
from .scan import scan_file
from .cleaning.rules import (
    URL_RE, URL_BODY_RE, HTML_TAG_RE, SITE_RE,
    NAV_RE, MOJI_RE, AD_TAIL_MAX, AD_MIN_BODY,
    AD_SHORT, AD_TINY, AD_AFTER, AD_HEAD_RE,
    _PROMO_WORDS, _SLIM_RE, _HEAD_BAN, _QUOTE_END,
    _BRACKET_END, _OPEN_ANY, _SENT_END, _ONLY_MAX,
    _ONLY_PUNCT, _SOFT_ONLY, _HARD_ONLY, _SEP_LINE,
    _HEAD_LINE, UNWRAP_MAX, RULES, DEFAULT_ON,
    T2S_PAIRS, _AMBI, _T2S, _VER_MARK,
    _VER_DECO, _DD_ANCHOR, _DD_MINLEN, _DD_FUZZY,
    _DD_RATIO, _DD_BLK_LEN, _DD_BLK_SIM, _DD_BLK_RUN,
    _DD_BLK_VOTE, _DD_BLK_TOP, _DD_BLK_EXT,
)
from .titles import (
    CHAPTER_PATTERNS, MAX_TITLE_LEN, MAX_INLINE_LEN, INLINE_MAX_HEAD,
    INLINE_MIN_TAIL, _INLINE_SPLIT, _INLINE_TAIL, CHAP_TPL,
    _META_LINE, _META_BARE_MAX, _META_BARE_NOPUNCT, _is_inline_body,
    _meta_head_line, is_chapter_title_line,
)
from .cleaning.para import (
    _is_block_line, _join_pair, _only_kind, fix_line_heads,
    scan_para_issues, unwrap_paragraphs, to_halfwidth, _slim,
    strip_url_tags, _residual,
)
from .cleaning.dedupe import (
    _t2s_map, _word_char, _norm_key, _trad_score,
    _is_ver_mark, _bi, _over, dedupe_script_dup,
    _title_key, _is_sep_gap, dedupe_chap_numbers, dedupe_chapter_titles,
)
from .cleaning.ads import _promo_only_line, _ad_split, _keep_idx
from .cleaning.pipeline import clean_text
from .images.net import (
    IMG_TIMEOUT, IMG_UA, IMG_RETRY, IMG_RETRY_BACKOFF,
    IMG_HARD_SLACK, IMG_READ_CHUNK, IMG_DL_TIMEOUT, IMG_MAX_BYTES,
    _IMG_TRAIL, _img_full_url, _read_body, _img_fetch_once,
    _img_fetch,
)
from .images.codec import (
    _IMG_MIME_BY_EXT, _IMG_EXT_BY_MIME, _IMG_KNOWN_EXT, _sniff_image_ext,
    image_mime, _to_jpeg, prepare_cover_image,
)
from .images.links import (
    IMG_EXTS, IMG_MIMES, _IMG_SUFFIX, _IMG_PAGE_EXT,
    _IMG_TAG_RE, _img_suffix, _img_worth_trying, _line_links,
    find_image_links, _is_image_url, _img_content_type, tag_attr,
    image_key, html_image_sources, image_links_in_text, _image_ext,
)
from .images.download import (
    IMG_DIRNAME, IMG_HREF_DIR, IMG_PREFETCH_BYTES,
    _fetch_image, _download_image, prefetch_images, _img_progress,
    _img_report, verify_cache, verify_image_links, save_images,
    download_images,
)
from .chapters.numbering import (
    CHAPTER_EXTRA_RE, _CN_DIGIT, _CN_UNIT, _NUM_CHARS,
    _EXTRA_NO_RE, _EXTRA_UNITS, _EXTRA_MARKS, _CHAP_NO_RE,
    _LEAD_NO_RE, _PART_HEAD_RE, _SEP_CHARS, _CHAP_LIKE_UNITS,
    cn_to_int, chapter_number_spans, parse_chap_numbers, split_title_levels,
    has_chap_number, is_extra_title,
)
from .chapters.check import (
    _CK_LABEL, _NOTE_HEAD_RE, _SPECIAL_HEADS, CHAPTER_HOLD_TITLES,
    _RP_LABEL, _Lv, _lv_ctx, _lv_has_child,
    _add_node, _infer_and_check, is_special_head, _extra_child_ok,
    _find_extra_sections, check_chapters, _report_meta, chapter_tree_report,
    chapter_toc_nodes, _ncx_points, _nav_list,
)
from .chapters.split import split_chapters, split_chapters_located
from .chapters.manual import (
    MANUAL_KEYS, manual_records, _src_row, manual_lines,
    locate_source_line, _locate_line,
)
from .export.naming import (
    _NAME_TOKEN, NAME_ILLEGAL, _NAME_EDGE, _NAME_LABEL,
    has_book_token, name_fmt_bad_chars, _drop_empty_token, apply_name_format,
)
from .export.txt import save_txt
from .export.epub import (
    CONTAINER, _COVER_EXT_BY_MIME, _COVER_PAGE, _PH_RE,
    _EPUB_LABEL, _img_tag_html, _put_back, _pic_block,
    _drop_url_tags, _para_with_images, write_epub,
)
from .export.summary import (
    SUMMARY_NAME, TRACE_KINDS, _TRACE_LABEL, _SUM_LABEL,
    _SUM_SEP, _SUM_SUB, _SUM_W_LINE, _SUM_W_REASON,
    _SUM_W_KIND, _pad_label, _sum_row, _reason_text,
    trace_reason, _sum_stats, summary_text, write_clean_summary,
)
from .theme import (
    STYLE_SUBDIR, DEFAULT_THEME, CUSTOM_PREFIX, THEME_PREVIEW_SIZE,
    THEME_THUMB_SUFFIX, CSS_DPI, THEME_PREVIEW_PPI, THEME_PPI_MIN,
    THEME_PPI_MAX, _THEME_META_RE, app_root, styles_dir,
    parse_theme, read_css, custom_theme_id, is_custom_theme,
    custom_theme_path, load_theme, theme_thumb_path, list_themes,
    _older_than, theme_css,
)
from .theme_preview import (
    _PREVIEW_IMG, _PREVIEW_BODY, _PREVIEW_BODY_LONG, _RENDER_PROFILE,
    clamp_ppi, theme_viewport, theme_preview_html, NoBrowser,
    RenderFailed, _render_profile, make_renderer, _set_scale_factor,
    render_png, render_theme_thumb,
)
from .cover import (
    COVER_SIZE, _COVER_IMG_EXTS, _COVER_FONTS, _cover_font_cache,
    COVER_STYLES, DEFAULT_COVER_STYLE, _COVER_DRAW, _load_font,
    _book_stem, _cover_images_in, find_cover_image, cover_style_ids,
    cover_style_name, cover_style_id, _draw_vcol, _vlayout,
    _draw_vtitle, _hwidth, _draw_htext, _fit_hfont,
    _draw_author, _vgradient, _dashed_rect, _cover_sujian, _cover_indigo,
    _cover_cinnabar, _cover_ink, _cover_minimal, _cover_rose,
    _cover_seachart, _cover_lemon, _cover_bamboo, _cover_terminal,
    make_cover, cover_for_book, download_cover_image,
)
from .store import (
    RULES_PACK_FORMAT, RULES_PACK_VERSION, compile_custom, export_rules_pack,
    parse_rules_pack, load_rules_pack, save_rules_pack, custom_to_text,
    text_to_custom, index_path, load_index, save_index,
    load_config, save_config,
)
from .tasks import (
    IMG_CONCURRENCY, _img_concurrency, IMG_TASK_MIN, IMG_TASK_MAX,
    IMG_TASK_SLACK, img_task_budget, _task_deadline, _task_state,
    _past, _Gate,
)
from .update import (
    OWNER, REPO, RELEASES_URL, ATOM_URL, LATEST_URL, API_URL, UpdateError,
    parse_version, is_newer, check_latest, parse_atom, download_update,
    current_exe_path, prepare_replacement, launch_updater, cleanup_update,
    update_status_path, read_update_status, clear_update_status,
    launch_marker_path, script_started_path, read_update_marker, clear_update_markers,
)
from .aio import (
    run_io, load_text_async, scan_file_async, file_md5_async,
    text_files_under_async, clean_text_async, split_chapters_async, split_chapters_located_async,
    write_text_async, write_text_crlf_async, load_index_async, save_index_async,
    load_config_async, save_config_async, load_rules_pack_async, save_rules_pack_async,
    save_txt_async, write_epub_async, write_clean_summary_async, make_cover_async,
    cover_for_book_async, prepare_cover_image_async, download_cover_image_async, _img_fetch_async,
    _img_content_type_async, _is_image_url_async, _fetch_image_async, _download_image_async,
    prefetch_images_async, verify_image_links_async, download_images_async, save_images_async,
    check_latest_async, download_update_async, prepare_replacement_async, launch_updater_async,
)
