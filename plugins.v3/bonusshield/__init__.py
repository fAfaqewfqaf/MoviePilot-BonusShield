from datetime import datetime
import re
from typing import Any, Dict, List, Optional, Tuple

import pytz

from app.core.config import settings
from app.db.systemconfig_oper import SystemConfigOper
from app.log import logger
from app.plugins import _PluginBase
from app.schemas.types import SystemConfigKey


_PRESET_RULES: List[Tuple[str, str, str, str]] = [
    ("block_sp", "屏蔽特典影片 [SP]", r"\[SP\d*\][^/]*$", "例：[SP]、[SP01]"),
    ("block_menu", "屏蔽藍光選單 [Menu]", r"\[Menu\][^/]*$", "例：[Menu]"),
    ("block_logo", "屏蔽片頭標誌 [Logo]", r"\[Logo\][^/]*$", "例：[Logo]"),
    ("block_ncop", "屏蔽無字幕片頭 [NCOP]", r"\[NCOP[^\]]*\][^/]*$", "例：[NCOP]、[NCOP Ver.2]"),
    ("block_nced", "屏蔽無字幕片尾 [NCED]", r"\[NCED[^\]]*\][^/]*$", "例：[NCED]、[NCED01]"),
    ("block_pv", "屏蔽宣傳片 [PV]", r"\[PV\d*\][^/]*$", "例：[PV]、[PV01]"),
    ("block_cm", "屏蔽廣告片 [CM]", r"\[CM\d*\][^/]*$", "例：[CM]、[CM02]"),
    ("block_trailer", "屏蔽預告片 [Trailer]", r"\[Trailer[^\]]*\][^/]*$", "例：[Trailer]、[Trailer #01]"),
]

_ALL_PRESET_PATTERNS = {pattern for _, _, pattern, _ in _PRESET_RULES}


class BonusShield(_PluginBase):
    """一鍵開關 MoviePilot 整理屏蔽詞（BDRip 特典／選單／預告片防護）"""

    # 插件名稱
    plugin_name = "特典整理屏蔽開關"
    # 插件描述
    plugin_desc = (
        "一鍵開關 MoviePilot 整理屏蔽詞，自動排除 BDRip 特典、選單、Logo、"
        "NCOP／NCED、PV、CM 與預告片，防止特典誤蓋正片並保留手動規則。"
    )
    # 插件圖標
    plugin_icon = "https://raw.githubusercontent.com/fAfaqewfqaf/MoviePilot-BonusShield/main/icons/bonusshield.png"
    # 插件版本
    plugin_version = "1.0.1"
    # 插件作者
    plugin_author = "fAfaqewfqaf"
    # 作者主頁
    author_url = "https://github.com/fAfaqewfqaf/MoviePilot-BonusShield"
    # 插件配置項 ID 前綴
    plugin_config_prefix = "bonusshield_"
    # 加載順序
    plugin_order = 25
    # 可使用的用戶級別
    auth_level = 1

    _enabled: bool = True
    _block_sp: bool = True
    _block_menu: bool = True
    _block_logo: bool = True
    _block_ncop: bool = True
    _block_nced: bool = True
    _block_pv: bool = True
    _block_cm: bool = True
    _block_trailer: bool = True
    _custom_patterns: str = ""

    def init_plugin(self, config: Optional[dict] = None) -> None:
        if config is not None:
            self._enabled = bool(config.get("enabled", True))
            for key, _, _, _ in _PRESET_RULES:
                setattr(self, f"_{key}", bool(config.get(key, True)))
            self._custom_patterns = str(config.get("custom_patterns") or "")

        self._sync_exclude_words()

    @staticmethod
    def _normalize_words(raw: Any) -> List[str]:
        if isinstance(raw, str):
            items = raw.splitlines()
        elif isinstance(raw, (list, tuple, set)):
            items = [str(w) for w in raw]
        else:
            items = []
        out: List[str] = []
        for w in items:
            w = w.strip()
            if w and w not in out:
                out.append(w)
        return out

    def _collect_desired_patterns(self) -> Tuple[List[str], List[str]]:
        if not self._enabled:
            return [], []

        desired: List[str] = []
        invalid: List[str] = []

        for key, _, pattern, _ in _PRESET_RULES:
            if getattr(self, f"_{key}", True) and pattern not in desired:
                desired.append(pattern)

        for raw_line in self._custom_patterns.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                re.compile(line)
            except re.error as err:
                logger.warning(f"[特典整理屏蔽開關] 自訂正則無效已略過「{line}」：{err}")
                invalid.append(f"{line}（{err}）")
                continue
            if line not in desired:
                desired.append(line)

        return desired, invalid

    def _sync_exclude_words(self) -> None:
        desired, invalid = self._collect_desired_patterns()
        prev_managed = set(self._normalize_words(self.get_data("managed_patterns")))
        owned_pool = prev_managed | _ALL_PRESET_PATTERNS

        try:
            config_oper = SystemConfigOper()
            current_raw = config_oper.get(SystemConfigKey.TransferExcludeWords)
        except Exception as err:
            logger.warning(f"[特典整理屏蔽開關] 讀取 TransferExcludeWords 失敗，延後同步：{err}")
            return

        current: List[str] = self._normalize_words(current_raw)
        manual: List[str] = [item for item in current if item not in owned_pool]
        owned_now: List[str] = [pat for pat in desired if pat not in manual]

        updated: List[str] = manual + owned_now

        if updated != current:
            ok = config_oper.set(SystemConfigKey.TransferExcludeWords, updated)
            if ok is False:
                logger.error("[特典整理屏蔽開關] 寫入 TransferExcludeWords 失敗。")
                return
            logger.info(
                f"[特典整理屏蔽開關] 已{'開啟' if self._enabled else '關閉'}屏蔽規則："
                f"插件管理 {len(owned_now)} 條、手動保留 {len(manual)} 條、共 {len(updated)} 條。"
            )
        else:
            logger.debug(
                f"[特典整理屏蔽開關] TransferExcludeWords 已為最新狀態（{len(updated)} 條）。"
            )

        now_str = datetime.now(tz=pytz.timezone(settings.TZ)).strftime("%Y-%m-%d %H:%M:%S")
        self.save_data("managed_patterns", owned_now)
        self.save_data("invalid_patterns", invalid)
        self.save_data("last_sync", now_str)

    def get_state(self) -> bool:
        return self._enabled

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        return []

    def get_api(self) -> List[Dict[str, Any]]:
        return []

    def get_service(self) -> List[Dict[str, Any]]:
        return []

    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        preset_cols = [
            {
                "component": "VCol",
                "props": {"cols": 12, "md": 6},
                "content": [
                    {
                        "component": "VSwitch",
                        "props": {
                            "model": key,
                            "label": label,
                            "hint": hint,
                            "persistent-hint": True,
                        },
                    }
                ],
            }
            for key, label, _, hint in _PRESET_RULES
        ]

        return [
            {
                "component": "VForm",
                "content": [
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12},
                                "content": [
                                    {
                                        "component": "VSwitch",
                                        "props": {
                                            "model": "enabled",
                                            "label": "啟用特典整理屏蔽開關（總開關）",
                                            "hint": "關閉時會移除本插件管理的規則，並完整保留你手動新增的屏蔽詞。",
                                            "persistent-hint": True,
                                        },
                                    }
                                ],
                            },
                            *preset_cols,
                            {
                                "component": "VCol",
                                "props": {"cols": 12},
                                "content": [
                                    {
                                        "component": "VTextarea",
                                        "props": {
                                            "model": "custom_patterns",
                                            "label": "自訂額外正則屏蔽規則（每行一條，選填）",
                                            "rows": 3,
                                            "placeholder": r"\[Extra\][^/]*$",
                                            "hint": "建議結尾加上 [^/]*$ 僅比對檔名，避免誤擋外層資料夾；以 # 開頭的列會視為註解。",
                                            "persistent-hint": True,
                                        },
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12},
                                "content": [
                                    {
                                        "component": "VAlert",
                                        "props": {
                                            "type": "info",
                                            "variant": "tonal",
                                            "text": (
                                                "預設規則皆以 [^/]*$ 錨定檔名結尾，只略過媒體整理階段的特典／選單檔案，"
                                                "完全不影響下載器原檔做種，也不會影響外層資料夾含有 SP 字樣的正片。"
                                            ),
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12},
                                "content": [
                                    {
                                        "component": "VAlert",
                                        "props": {
                                            "type": "warning",
                                            "variant": "tonal",
                                            "text": (
                                                "卸載插件前請先關閉總開關並儲存；插件停機／重載時不會清除規則，"
                                                "直接卸載會讓已寫入的屏蔽詞保留在「設定 → 整理 → 整理屏蔽詞」，需手動刪除。"
                                            ),
                                        },
                                    }
                                ],
                            },
                        ],
                    },
                ],
            }
        ], {
            "enabled": True,
            "block_sp": True,
            "block_menu": True,
            "block_logo": True,
            "block_ncop": True,
            "block_nced": True,
            "block_pv": True,
            "block_cm": True,
            "block_trailer": True,
            "custom_patterns": "",
        }

    def get_page(self) -> List[dict]:
        managed = [str(w) for w in (self.get_data("managed_patterns") or []) if w]
        invalid = [str(w) for w in (self.get_data("invalid_patterns") or []) if w]
        last_sync = str(self.get_data("last_sync") or "尚未同步")

        try:
            current = self._normalize_words(
                SystemConfigOper().get(SystemConfigKey.TransferExcludeWords)
            )
        except Exception:
            current = list(managed)

        managed_set = set(managed) | _ALL_PRESET_PATTERNS
        manual_count = sum(1 for w in current if w not in managed_set)

        if self._enabled:
            alert_type = "success"
            status_text = (
                f"屏蔽保護已開啟 ｜ 插件規則 {len(managed)} 條 ｜ "
                f"手動規則 {manual_count} 條 ｜ 目前生效總數 {len(current)} 條 ｜ 上次同步：{last_sync}"
            )
        else:
            alert_type = "warning"
            status_text = (
                f"屏蔽保護已關閉（特典將正常進入整理比對）｜ "
                f"手動保留規則 {manual_count} 條 ｜ 上次同步：{last_sync}"
            )

        content: List[dict] = [
            {"component": "VAlert", "props": {"type": alert_type, "variant": "tonal", "text": status_text}},
        ]

        if invalid:
            content.append(
                {
                    "component": "VAlert",
                    "props": {
                        "type": "error",
                        "variant": "tonal",
                        "class": "mt-2",
                        "text": "以下自訂正則語法無效，已略過：" + "；".join(invalid),
                    },
                }
            )

        preset_labels = {pattern: label for _, label, pattern, _ in _PRESET_RULES}
        rows = []
        for idx, pat in enumerate(current, start=1):
            if pat in managed:
                source = "插件預設" if pat in preset_labels else "插件自訂"
                note = preset_labels.get(pat, "使用者於本插件新增")
            else:
                source = "手動規則"
                note = "系統設定既有屏蔽詞（插件不干涉）"
            rows.append(
                {
                    "component": "tr",
                    "props": {"class": "text-sm"},
                    "content": [
                        {"component": "td", "text": str(idx)},
                        {"component": "td", "text": pat},
                        {"component": "td", "text": source},
                        {"component": "td", "text": note},
                    ],
                }
            )

        if rows:
            content.append(
                {
                    "component": "VTable",
                    "props": {"hover": True, "class": "mt-3"},
                    "content": [
                        {
                            "component": "thead",
                            "content": [
                                {
                                    "component": "tr",
                                    "content": [
                                        {"component": "th", "props": {"class": "text-start ps-4"}, "text": "#"},
                                        {"component": "th", "props": {"class": "text-start ps-4"}, "text": "生效正則表達式"},
                                        {"component": "th", "props": {"class": "text-start ps-4"}, "text": "來源"},
                                        {"component": "th", "props": {"class": "text-start ps-4"}, "text": "說明"},
                                    ],
                                }
                            ],
                        },
                        {"component": "tbody", "content": rows},
                    ],
                }
            )
        else:
            content.append(
                {
                    "component": "VAlert",
                    "props": {
                        "type": "info",
                        "variant": "text",
                        "class": "mt-2",
                        "text": "目前 TransferExcludeWords 無任何生效規則。",
                    },
                }
            )

        return content

    def stop_service(self) -> None:
        # 停機或熱重載時不主動清除屏蔽規則，只有在使用者明確關閉開關時才移除。
        pass
