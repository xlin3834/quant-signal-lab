"""Detect the ten existing Drive category folders. Never create folders."""
from __future__ import annotations

from workbench.datacenter.config import CATEGORY_SPECS, FOLDER_MIME


class FolderError(ValueError):
    """The shared Drive folder does not match the expected category layout."""


def detect_category_folders(children: list[dict]) -> dict:
    """Match listed children by name prefix. Does not create anything.

    Returns {code: {id, name, known_id_match}}. Missing categories stay absent
    and are reported; callers must not create replacements.
    """
    folders = [
        item for item in children
        if item.get("mimeType") == FOLDER_MIME or item.get("mimeType") is None
    ]
    found = {}
    extras = []
    for spec in CATEGORY_SPECS:
        matches = [
            item for item in folders
            if str(item.get("name") or "").startswith(spec["code"] + " ")
            or str(item.get("name") or "") == spec["name"]
        ]
        if len(matches) > 1:
            raise FolderError(f"分类 {spec['code']} 出现重复文件夹，已停止同步，不会再新建目录。")
        if not matches:
            continue
        item = matches[0]
        found[spec["code"]] = {
            "id": item["id"],
            "name": item.get("name") or spec["name"],
            "expected_name": spec["name"],
            "known_id": spec["known_id"],
            "known_id_match": item["id"] == spec["known_id"],
        }
    known_ids = {spec["known_id"] for spec in CATEGORY_SPECS}
    found_ids = {item["id"] for item in found.values()}
    for item in folders:
        if item.get("id") not in found_ids and item.get("id") not in known_ids:
            extras.append({"id": item.get("id"), "name": item.get("name")})
    missing = [spec["code"] for spec in CATEGORY_SPECS if spec["code"] not in found]
    return {
        "folders": found,
        "missing": missing,
        "extras": extras,
        "complete": not missing and len(found) == 10,
        "created": [],
    }


def require_complete(detected: dict) -> dict:
    if detected.get("created"):
        raise FolderError("同步过程试图创建目录，已中止。")
    if not detected.get("complete"):
        missing = "、".join(detected.get("missing") or [])
        raise FolderError(f"未识别到全部分类文件夹（缺少 {missing}）。不会新建目录。")
    return detected["folders"]
