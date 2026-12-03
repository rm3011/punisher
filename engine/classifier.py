from __future__ import annotations
import os
import re
from urllib.parse import urlparse


def _basename(path: str) -> str:
    return os.path.basename(path).lower() if path else ""


def is_browser_process(exe_path: str | None) -> bool:
    name = _basename(exe_path or "")
    if not name:
        return False
    browser_keywords = ["chrome", "brave", "msedge", "edge", "firefox", "opera", "vivaldi"]
    return any(kw in name for kw in browser_keywords)


def is_app_productive(exe_path: str | None, cfg: dict) -> bool:
    #In blocklist mode: if it's NOT in the blocked list, it's productive.
    name = _basename(exe_path or "")
    if not name:
        return True
    
    blocked = {_basename(p) for p in cfg.get("blocked_apps", [])}
    return name not in blocked


def _extract_keywords(site_input: str) -> set[str]:
    keywords = set()
    s = site_input.strip().lower()
    if not s:
        return keywords

    if "://" in s or "/" in s:
        try:
            parsed = urlparse(s if "://" in s else f"http://{s}")
            host = parsed.hostname or ""
            if host:
                s = host
        except Exception:
            pass

    s = s.replace("www.", "")
    parts = s.split(".")
    
    for part in parts:
        if part in {"com", "org", "net", "io", "in", "co", "edu", "gov", "ai"}:
            continue
        if len(part) >= 3:
            keywords.add(part)
        for sub in re.split(r"[-_]", part):
            if len(sub) >= 3:
                keywords.add(sub)

    return keywords


def is_site_productive(window_title: str | None, cfg: dict) -> bool:
    #In blocklist mode: if the title matches a blocked keyword, it is NOT productive.
    if not window_title:
        return True
        
    text = window_title.lower()
    blocked_sites = cfg.get("blocked_sites", [])
    
    for site in blocked_sites:
        keywords = _extract_keywords(site)
        for kw in keywords:
            if kw in text:
                return False  
                
    return True 