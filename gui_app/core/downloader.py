import hashlib
import os
import re
import shutil
import time
import zipfile
from typing import Optional, Dict, Callable, List

from gui_app.config.api import HEADERS
from gui_app.core.api_client import ApiClient


class Downloader:
    SUIT_RESOURCE_TYPES = {
        "card": "动态卡片",
        "emoji_package": "表情包",
        "card_bg": "评论装扮",
        "thumbup": "点赞特效",
        "loading": "加载动画",
        "play_icon": "进度条",
        "skin": "个性主题",
        "space_bg": "空间海报"
    }

    COLLECTIBLE_RESOURCE_TYPES = {
        "card_img": "动态卡片图片",
        "video_list": "动态卡片视频",
        "cover": "封面",
        "comment_bg": "评论背景",
        "dynamic_theme": "动态主题",
        "dynamic_emoji": "动态表情包",
        "avatar_pendant": "头像挂件",
        "right_assets": "权益素材"
    }

    def __init__(self):
        self._is_running = True
        self._is_paused = False

    def pause(self):
        self._is_paused = True

    def resume(self):
        self._is_paused = False

    def stop(self):
        self._is_running = False

    def _check_paused(self):
        while self._is_paused and self._is_running:
            time.sleep(0.1)

    def download_file(self, url: str, save_path: str) -> bool:
        import requests  # 延迟加载：启动时不导入网络栈

        if not self._is_running:
            return False
        try:
            resp = requests.get(url, headers=HEADERS, timeout=60, stream=True)
            resp.raise_for_status()
            total_size = int(resp.headers.get("content-length", 0))
            downloaded = 0
            with open(save_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    if not self._is_running:
                        return False
                    self._check_paused()
                    f.write(chunk)
                    downloaded += len(chunk)
            return True
        except Exception as e:
            if os.path.exists(save_path):
                try:
                    os.remove(save_path)
                except:
                    pass
            raise Exception(f"下载失败 {url}: {e}")

    @staticmethod
    def sanitize_filename(name: str) -> str:
        # 半角问号 ? 容易漏掉，B 站表情名里就有 "FallOut!?" 这种
        illegal_chars = r'[<>:"/\\|?？*\x00-\x1f\x7f]'
        name = re.sub(illegal_chars, "_", name)
        # 去掉首尾空白和点（Windows 会忽略结尾的点和空格）
        name = name.strip().strip(" .")
        # CON/PRN/AUX/NUL/COM1~9/LPT1~9 是 Windows 保留设备名，不能直接用
        reserved = {"CON", "PRN", "AUX", "NUL"}
        reserved.update("COM%d" % i for i in range(1, 10))
        reserved.update("LPT%d" % i for i in range(1, 10))
        if name.upper().split(".")[0] in reserved:
            name = "_" + name
        # 名称被清空或过长时兜底，避免生成 ".png" 或超长路径
        name = name[:200] or "未命名"
        return name

    CARD_BG_IMAGE_KEYS = ("image", "image_preview_small")
    THUMBUP_IMAGE_KEYS = ("image_ani", "image_ani_cut", "image_preview", "image")

    @staticmethod
    def url_ext(url: str, default: str) -> str:
        """B 站图片 URL 可能带 ? 参数和 @裁剪 后缀，取真正的文件扩展名。"""
        path = url.split("?", 1)[0].split("@", 1)[0]
        return os.path.splitext(path)[1] or default

    @staticmethod
    def url_entries(props: dict, keys) -> list:
        """按给定顺序挑出真正可下载的 URL，接口字段缺失时自动跳过。"""
        entries = []
        for key in keys:
            value = props.get(key)
            if isinstance(value, str) and value.startswith("http"):
                entries.append((key, value))
        return entries

    # 资源类别 -> 本地子目录（供界面判断“是否已下载”）
    SUIT_RESOURCE_DIRS = {
        "card": "动态卡片",
        "emoji_package": "表情包",
        "card_bg": "评论装扮",
        "thumbup": "点赞特效",
        "loading": "加载动画",
        "play_icon": "进度条",
        "skin": "个性主题",
        "space_bg": "空间海报"
    }

    COLLECTIBLE_RESOURCE_DIRS = {
        "card_img": "卡片图片",
        "video_list": "卡片视频",
        "cover": "封面",
        "comment_bg": "评论背景",
        "dynamic_theme": "动态主题",
        "dynamic_emoji": "动态表情包",
        "avatar_pendant": "头像挂件",
        "right_assets": "权益素材"
    }

    IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")
    VIDEO_EXTS = (".mp4", ".flv", ".webm", ".mov", ".m4v")

    @staticmethod
    def collectible_resource_dir(name: str, resource_key: str, base_dir: str) -> str:
        """新版收藏集资源目录：每类资源独立成子文件夹。"""
        root = os.path.join(base_dir, "收藏集", Downloader.sanitize_filename(name))
        return os.path.join(
            root,
            Downloader.COLLECTIBLE_RESOURCE_DIRS.get(resource_key, resource_key),
        )

    @staticmethod
    def item_dir(item: dict, base_dir: str) -> str:
        """一个搜索结果项对应的本地根目录"""
        category = "收藏集" if item.get("part_id", 0) == 0 else "装扮"
        return os.path.join(base_dir, category, Downloader.sanitize_filename(item.get("name", "未知")))

    @staticmethod
    def resource_dir(item: dict, resource_key: str, base_dir: str) -> str:
        """某一类资源的本地目录；收藏集优先使用新版分类子目录，并兼容旧版根目录。"""
        root = Downloader.item_dir(item, base_dir)
        if item.get("part_id", 0) == 0:
            subdir = Downloader.collectible_resource_dir(
                item.get("name", "未知"), resource_key, base_dir
            )
            # 旧版卡片/视频/封面直接放在收藏集根目录，需要兼容
            if resource_key in ("card_img", "video_list", "cover"):
                try:
                    if os.path.isdir(subdir) and any(os.scandir(subdir)):
                        return subdir
                except OSError:
                    pass
                return root
            return subdir
        return os.path.join(root, Downloader.SUIT_RESOURCE_DIRS.get(resource_key, resource_key))

    @staticmethod
    def _has_file(path: str, suffixes=None, prefix: str = "") -> bool:
        try:
            for entry in os.scandir(path):
                if not entry.is_file():
                    continue
                name = entry.name.lower()
                if prefix and not name.startswith(prefix):
                    continue
                if suffixes and os.path.splitext(name)[1].lower() not in suffixes:
                    continue
                return True
        except OSError:
            return False
        return False

    @staticmethod
    def is_resource_downloaded(item: dict, resource_key: str, base_dir: str) -> bool:
        """文件夹里有东西才算已下载，空目录不算。"""
        path = Downloader.resource_dir(item, resource_key, base_dir)
        if not base_dir or not os.path.isdir(path):
            return False

        if item.get("part_id", 0) == 0:
            if resource_key == "cover":
                if os.path.basename(path) == Downloader.COLLECTIBLE_RESOURCE_DIRS["cover"]:
                    return Downloader._has_file(path, Downloader.IMAGE_EXTS)
                return Downloader._has_file(path, Downloader.IMAGE_EXTS, "cover.")
            if resource_key == "card_img":
                return Downloader._has_file(path, Downloader.IMAGE_EXTS)
            if resource_key == "video_list":
                return Downloader._has_file(path, Downloader.VIDEO_EXTS)
            if resource_key == "dynamic_theme":
                # 旧版主题目录里只有展示图/视频，不算真正的原始素材
                try:
                    for entry in os.scandir(path):
                        if entry.is_file() and entry.name.lower().endswith(".zip"):
                            return True
                        if entry.is_dir() and Downloader._has_file(
                                entry.path, Downloader.IMAGE_EXTS + Downloader.VIDEO_EXTS):
                            return True
                except OSError:
                    return False
                return False
            return Downloader._has_file(path)

        return Downloader._has_file(path)

    @staticmethod
    def _collectible_resource_key(row: dict) -> str:
        """把 collect_list 里的奖励映射到界面资源类别。"""
        name = str(row.get("redeem_item_name") or "")
        type_name = str(row.get("redeem_item_type_name") or "")
        redeem_type = row.get("redeem_item_type")

        if "评论背景" in name or "评论背景" in type_name or redeem_type == 1001:
            return "comment_bg"
        if "主题" in name or "主题" in type_name or redeem_type == 5:
            return "dynamic_theme"
        if "表情" in name or "表情" in type_name or redeem_type == 15:
            return "dynamic_emoji"
        if "挂件" in name or "挂件" in type_name or redeem_type == 3:
            return "avatar_pendant"
        return ""

    @classmethod
    def _collectible_theme_ids(cls, detail: dict) -> List[tuple]:
        """收集 collect_list 里主题奖励对应的原始组件 ID。"""
        result = []
        seen = set()
        collect = detail.get("collect_list", {}) or {}
        for group in ("collect_infos", "collect_chain"):
            for row in collect.get(group, []) or []:
                if row.get("redeem_item_type") != 5 and cls._collectible_resource_key(row) != "dynamic_theme":
                    continue
                name = cls.sanitize_filename(row.get("redeem_item_name") or "未命名主题")
                raw_ids = str(row.get("redeem_item_id") or "")
                for part in raw_ids.split("&"):
                    item_id = part.strip()
                    if item_id and item_id not in seen:
                        seen.add(item_id)
                        result.append((name, item_id))
        return result

    @classmethod
    def _collectible_theme_packages(cls, detail: dict, log_callback=None) -> List[dict]:
        """主题的原始素材在 benefit 接口里，详情里的图/视频只是展示。"""
        packages = []
        for fallback_name, item_id in cls._collectible_theme_ids(detail):
            try:
                benefit = ApiClient.get_garb_benefit(item_id)
            except Exception as exc:
                if log_callback:
                    log_callback(f"✗ 动态主题：获取 {fallback_name} 原始素材信息失败：{exc}")
                continue
            if not benefit or benefit.get("part_id") != 9:
                continue
            props = benefit.get("properties") or {}
            package_url = props.get("package_url")
            if not isinstance(package_url, str) or not package_url.startswith("http"):
                continue
            theme_name = cls.sanitize_filename(benefit.get("name") or fallback_name)
            packages.append({
                "filename": theme_name,
                "url": package_url,
                "md5": str(props.get("package_md5") or ""),
            })
        return packages

    @classmethod
    def _collectible_tasks(cls, detail: dict, cover_url: str,
                           theme_packages: List[dict] = None) -> dict:
        """把收藏集详情里的所有可下载 URL 按类别整理出来。"""
        tasks = {key: [] for key in cls.COLLECTIBLE_RESOURCE_TYPES}

        def add(key: str, filename: str, url, label: str = "", **extra):
            if isinstance(url, str) and url.startswith("http"):
                task = {
                    "key": key,
                    "filename": cls.sanitize_filename(filename or "资源"),
                    "url": url,
                    "label": label or cls.COLLECTIBLE_RESOURCE_TYPES[key],
                }
                task.update(extra)
                tasks[key].append(task)

        # 收藏集封面（搜索结果的 image_cover 优先）
        add("cover", "cover", cover_url or detail.get("cover", ""))

        # 动态卡片：图片 + 所有清晰度的视频
        for entry in detail.get("item_list", []) or []:
            card = entry.get("card_info", {}) or {}
            card_name = cls.sanitize_filename(card.get("card_name") or "未知卡片")
            add("card_img", card_name, card.get("card_img"))
            video_list = card.get("video_list") or []
            for index, video_url in enumerate(video_list, 1):
                filename = card_name if len(video_list) == 1 else f"{card_name}_{index}"
                add("video_list", filename, video_url)

        # 评论背景 / 动态表情包 / 头像挂件仍用详情里的资源；动态主题单独走原始素材包
        collect = detail.get("collect_list", {}) or {}
        field_suffix = {
            "redeem_item_image": "",
            "redeem_item_image_download": "_download",
            "redeem_detail_image": "_detail",
        }
        for group in ("collect_infos", "collect_chain"):
            for row in collect.get(group, []) or []:
                key = cls._collectible_resource_key(row)
                if not key or key == "dynamic_theme":
                    continue
                name = cls.sanitize_filename(row.get("redeem_item_name") or "未命名资源")
                for field, suffix in field_suffix.items():
                    add(key, f"{name}{suffix}", row.get(field))
                for index, video_url in enumerate(row.get("redeem_detail_videos") or [], 1):
                    add(key, f"{name}_视频{index}", video_url)

        for package in theme_packages or []:
            add("dynamic_theme", package["filename"], package["url"],
                "动态主题原始素材", kind="theme_package", md5=package.get("md5", ""))

        # 权益素材：右侧权益图，避免遗漏卡的特效资源
        for index, row in enumerate(detail.get("act_rights_infos", []) or [], 1):
            tag = row.get("rights_type") or index
            add("right_assets", f"权益_{tag}", row.get("resource"))

        return tasks

    @staticmethod
    def _unique_path(directory: str, filename: str) -> str:
        path = os.path.join(directory, filename)
        if not os.path.exists(path):
            return path
        stem, ext = os.path.splitext(filename)
        index = 2
        while True:
            candidate = os.path.join(directory, f"{stem}_{index}{ext}")
            if not os.path.exists(candidate):
                return candidate
            index += 1

    @staticmethod
    def _md5(path: str) -> str:
        digest = hashlib.md5()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _zip_target(directory: str, member: str) -> str:
        root = os.path.abspath(directory)
        target = os.path.abspath(os.path.join(root, member))
        if os.path.commonpath([root, target]) != root:
            raise Exception(f"压缩包内存在不安全路径：{member}")
        return target

    def _download_theme_package(self, task: dict, directory: str, log_callback=None) -> bool:
        filename = task["filename"]
        zip_path = self._unique_path(directory, f"{filename}_主题包.zip")
        if not self.download_file(task["url"], zip_path):
            return False

        try:
            expected_md5 = str(task.get("md5") or "")
            if expected_md5 and self._md5(zip_path).lower() != expected_md5.lower():
                raise Exception("主题包 MD5 校验失败")

            extract_dir = os.path.join(directory, filename)
            os.makedirs(extract_dir, exist_ok=True)
            count = 0
            with zipfile.ZipFile(zip_path) as archive:
                for info in archive.infolist():
                    if info.is_dir():
                        continue
                    target = self._zip_target(extract_dir, info.filename)
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    with archive.open(info) as source, open(target, "wb") as destination:
                        shutil.copyfileobj(source, destination)
                    count += 1
        except Exception:
            if os.path.exists(zip_path):
                try:
                    os.remove(zip_path)
                except OSError:
                    pass
            raise

        if log_callback:
            log_callback(f"  └ 已解包 {count} 个原始素材：{os.path.basename(extract_dir)}")
        return True

    def download_collectible(self, name: str, act_id: int, lottery_id: int, base_dir: str,
                             progress_callback=None, log_callback=None,
                             pause_check_callback: Callable = None,
                             resource_types: List[str] = None, cover_url: str = "") -> int:
        if log_callback:
            log_callback(f"正在获取收藏集详情：{name}")

        detail = ApiClient.get_dlc_detail(act_id, lottery_id)
        if not detail:
            raise Exception("无法获取收藏集详情")

        if resource_types is None:
            resource_types = list(self.COLLECTIBLE_RESOURCE_TYPES.keys())

        theme_packages = []
        if "dynamic_theme" in resource_types:
            if log_callback:
                log_callback("正在获取动态主题原始素材信息...")
            theme_packages = self._collectible_theme_packages(detail, log_callback)
            if log_callback and not theme_packages:
                log_callback("未找到动态主题原始素材包，跳过该类别")

        tasks = self._collectible_tasks(detail, cover_url, theme_packages)
        selected = []
        for key in resource_types:
            selected.extend(tasks.get(key, []))

        if not selected:
            if log_callback:
                log_callback("该收藏集没有可下载的资源")
            return 0

        directories = {}
        for key in resource_types:
            directory = self.collectible_resource_dir(name, key, base_dir)
            os.makedirs(directory, exist_ok=True)
            directories[key] = directory

        downloaded_count = 0
        total = len(selected)
        for index, task in enumerate(selected, 1):
            if not self._is_running:
                break
            if pause_check_callback:
                pause_check_callback()

            key = task["key"]
            filename = task["filename"]
            label = task["label"]
            try:
                if task.get("kind") == "theme_package":
                    done = self._download_theme_package(task, directories[key], log_callback)
                else:
                    ext = self.url_ext(task["url"], ".png")
                    path = self._unique_path(directories[key], f"{filename}{ext}")
                    done = self.download_file(task["url"], path)
                    if done and log_callback:
                        log_callback(f"✓ {label}：{os.path.basename(path)}")
                if done:
                    downloaded_count += 1
            except Exception as exc:
                if log_callback:
                    log_callback(f"✗ {label}：{filename} 下载失败：{exc}")

            if progress_callback:
                progress_callback(
                    int((index / total) * 100),
                    f"正在处理{label}：{filename}...",
                )

        if log_callback:
            log_callback(f"\n收藏集下载完成，共下载 {downloaded_count} 个文件")
        return downloaded_count

    def download_suit(self, name: str, item_id: int, base_dir: str,
                      progress_callback=None, log_callback=None,
                      pause_check_callback: Callable = None,
                      resource_types: List[str] = None) -> int:
        if log_callback:
            log_callback(f"正在获取装扮详情：{name}")

        detail = ApiClient.get_suit_detail(item_id)
        if not detail:
            raise Exception("无法获取装扮详情")

        if resource_types is None:
            resource_types = list(self.SUIT_RESOURCE_TYPES.keys())

        suit_items = detail.get("suit_items", {})
        if not suit_items:
            if log_callback:
                log_callback("该装扮没有可下载的素材")
            return 0

        suit_dir = os.path.join(base_dir, "装扮", self.sanitize_filename(name))
        os.makedirs(suit_dir, exist_ok=True)

        downloaded_count = 0
        total_files = 0

        resource_count_map = {}
        for resource_type in resource_types:
            items = suit_items.get(resource_type, [])
            if resource_type == "emoji_package":
                for emoji_item in items:
                    emoji_items = emoji_item.get("items", [])
                    resource_count_map[resource_type] = resource_count_map.get(resource_type, 0) + len(emoji_items)
            elif resource_type == "space_bg":
                for bg_item in items:
                    props = bg_item.get("properties", {})
                    image_pairs = {}
                    for key, value in props.items():
                        if not value:
                            continue
                        match = re.match(r'image(\d+)_(landscape|portrait)', key)
                        if match:
                            num = match.group(1)
                            if num not in image_pairs:
                                image_pairs[num] = 0
                            image_pairs[num] += 1
                    resource_count_map[resource_type] = resource_count_map.get(resource_type, 0) + sum(image_pairs.values())
            elif resource_type == "skin":
                resource_count_map[resource_type] = resource_count_map.get(resource_type, 0) + len(items) * 3
            elif resource_type in ("card_bg", "thumbup"):
                keys = self.CARD_BG_IMAGE_KEYS if resource_type == "card_bg" else self.THUMBUP_IMAGE_KEYS
                for res_item in items:
                    props = res_item.get("properties", {})
                    count = len(self.url_entries(props, keys))
                    resource_count_map[resource_type] = resource_count_map.get(resource_type, 0) + max(count, 1)
            else:
                resource_count_map[resource_type] = resource_count_map.get(resource_type, 0) + len(items)

        total_files = sum(resource_count_map.values())
        current_file = 0

        if "card" in resource_types and suit_items.get("card"):
            card_dir = os.path.join(suit_dir, "动态卡片")
            os.makedirs(card_dir, exist_ok=True)

            for card_item in suit_items["card"]:
                if not self._is_running:
                    break
                if pause_check_callback:
                    pause_check_callback()
                card_name = card_item.get("name", "未知卡片")
                card_name = self.sanitize_filename(card_name)

                props = card_item.get("properties", {})
                image_url = props.get("image")
                if image_url:
                    img_ext = os.path.splitext(image_url.split("?")[0])[1] or ".png"
                    img_path = os.path.join(card_dir, f"{card_name}{img_ext}")
                    if self.download_file(image_url, img_path):
                        if log_callback:
                            log_callback(f"✓ 动态卡片：{card_name}")
                        downloaded_count += 1

                fans_image = props.get("fans_image")
                if fans_image:
                    img_ext = os.path.splitext(fans_image.split("?")[0])[1] or ".png"
                    img_path = os.path.join(card_dir, f"{card_name}_fans{img_ext}")
                    if self.download_file(fans_image, img_path):
                        if log_callback:
                            log_callback(f"✓ 动态卡片粉丝图：{card_name}")
                        downloaded_count += 1

                current_file += 1
                if progress_callback:
                    overall_percent = int((current_file / total_files) * 100)
                    progress_callback(overall_percent, f"正在处理动态卡片 {card_name}...")

        if "emoji_package" in resource_types and suit_items.get("emoji_package"):
            emoji_dir = os.path.join(suit_dir, "表情包")
            os.makedirs(emoji_dir, exist_ok=True)

            for emoji_item in suit_items["emoji_package"]:
                items = emoji_item.get("items", [])
                for item in items:
                    if not self._is_running:
                        break
                    if pause_check_callback:
                        pause_check_callback()
                    item_name = item.get("name", "")
                    match = re.match(r'\[.*?_(.*?)\]', item_name)
                    if match:
                        emoji_name = match.group(1)
                    else:
                        emoji_name = item_name
                    emoji_name = self.sanitize_filename(emoji_name)

                    img_url = item.get("properties", {}).get("image")
                    if img_url:
                        img_ext = os.path.splitext(img_url.split("?")[0])[1] or ".png"
                        img_path = os.path.join(emoji_dir, f"{emoji_name}{img_ext}")
                        if self.download_file(img_url, img_path):
                            if log_callback:
                                log_callback(f"✓ 表情包：{emoji_name}")
                            downloaded_count += 1
                    current_file += 1
                    if progress_callback:
                        overall_percent = int((current_file / total_files) * 100)
                        progress_callback(overall_percent, f"正在处理表情包 {emoji_name}...")

        if "card_bg" in resource_types and suit_items.get("card_bg"):
            card_bg_dir = os.path.join(suit_dir, "评论装扮")
            os.makedirs(card_bg_dir, exist_ok=True)

            for index, bg_item in enumerate(suit_items["card_bg"], 1):
                if not self._is_running:
                    break
                if pause_check_callback:
                    pause_check_callback()
                bg_name = bg_item.get("name") or f"评论装扮{index}"
                bg_name = self.sanitize_filename(bg_name)

                props = bg_item.get("properties", {})
                entries = self.url_entries(props, self.CARD_BG_IMAGE_KEYS)
                for key, image_url in entries:
                    img_ext = self.url_ext(image_url, ".png")
                    suffix = "" if key == "image" else f"_{key}"
                    img_path = os.path.join(card_bg_dir, f"{bg_name}{suffix}{img_ext}")
                    if self.download_file(image_url, img_path):
                        downloaded_count += 1
                        if log_callback:
                            log_callback(f"✓ 评论装扮：{os.path.basename(img_path)}")
                    current_file += 1
                if not entries:
                    current_file += 1
                if progress_callback:
                    overall_percent = int((current_file / total_files) * 100)
                    progress_callback(overall_percent, f"正在处理评论装扮 {bg_name}...")

        if "thumbup" in resource_types and suit_items.get("thumbup"):
            thumbup_dir = os.path.join(suit_dir, "点赞特效")
            os.makedirs(thumbup_dir, exist_ok=True)

            for index, thumbup_item in enumerate(suit_items["thumbup"], 1):
                if not self._is_running:
                    break
                if pause_check_callback:
                    pause_check_callback()
                thumbup_name = thumbup_item.get("name") or f"点赞特效{index}"
                thumbup_name = self.sanitize_filename(thumbup_name)

                props = thumbup_item.get("properties", {})
                entries = self.url_entries(props, self.THUMBUP_IMAGE_KEYS)
                for key, image_url in entries:
                    img_ext = self.url_ext(image_url, ".png")
                    img_path = os.path.join(thumbup_dir, f"{thumbup_name}_{key}{img_ext}")
                    if self.download_file(image_url, img_path):
                        downloaded_count += 1
                        if log_callback:
                            log_callback(f"✓ 点赞特效：{os.path.basename(img_path)}")
                    current_file += 1
                if not entries:
                    current_file += 1
                if progress_callback:
                    overall_percent = int((current_file / total_files) * 100)
                    progress_callback(overall_percent, f"正在处理点赞特效 {thumbup_name}...")

        if "loading" in resource_types and suit_items.get("loading"):
            loading_dir = os.path.join(suit_dir, "加载动画")
            os.makedirs(loading_dir, exist_ok=True)

            for loading_item in suit_items["loading"]:
                if not self._is_running:
                    break
                if pause_check_callback:
                    pause_check_callback()
                loading_name = loading_item.get("name", "未知加载动画")
                loading_name = self.sanitize_filename(loading_name)

                props = loading_item.get("properties", {})
                loading_url = props.get("loading_url")
                if loading_url:
                    ext = os.path.splitext(loading_url.split("?")[0])[1] or ".webp"
                    file_path = os.path.join(loading_dir, f"{loading_name}{ext}")
                    if self.download_file(loading_url, file_path):
                        if log_callback:
                            log_callback(f"✓ 加载动画：{loading_name}")
                        downloaded_count += 1

                loading_frame_url = props.get("loading_frame_url")
                if loading_frame_url:
                    ext = os.path.splitext(loading_frame_url.split("?")[0])[1] or ".png"
                    file_path = os.path.join(loading_dir, f"{loading_name}_frame{ext}")
                    if self.download_file(loading_frame_url, file_path):
                        if log_callback:
                            log_callback(f"✓ 加载动画帧：{loading_name}")
                        downloaded_count += 1

                current_file += 1
                if progress_callback:
                    overall_percent = int((current_file / total_files) * 100)
                    progress_callback(overall_percent, f"正在处理加载动画 {loading_name}...")

        if "play_icon" in resource_types and suit_items.get("play_icon"):
            play_icon_dir = os.path.join(suit_dir, "进度条")
            os.makedirs(play_icon_dir, exist_ok=True)

            for play_icon_item in suit_items["play_icon"]:
                if not self._is_running:
                    break
                if pause_check_callback:
                    pause_check_callback()
                play_icon_name = play_icon_item.get("name", "未知进度条")
                play_icon_name = self.sanitize_filename(play_icon_name)

                props = play_icon_item.get("properties", {})
                for key, value in props.items():
                    if not value or not isinstance(value, str) or not value.startswith("http"):
                        continue
                    ext = os.path.splitext(value.split("?")[0])[1] or ".png"
                    file_path = os.path.join(play_icon_dir, f"{play_icon_name}_{key}{ext}")
                    if self.download_file(value, file_path):
                        if log_callback:
                            log_callback(f"✓ 进度条{key}：{play_icon_name}")
                        downloaded_count += 1

                current_file += 1
                if progress_callback:
                    overall_percent = int((current_file / total_files) * 100)
                    progress_callback(overall_percent, f"正在处理进度条 {play_icon_name}...")

        if "skin" in resource_types and suit_items.get("skin"):
            skin_dir = os.path.join(suit_dir, "个性主题")
            os.makedirs(skin_dir, exist_ok=True)

            for skin_item in suit_items["skin"]:
                if not self._is_running:
                    break
                if pause_check_callback:
                    pause_check_callback()
                skin_name = skin_item.get("name", "未知主题")
                skin_name = self.sanitize_filename(skin_name)

                props = skin_item.get("properties", {})
                for key, value in props.items():
                    if not value or not isinstance(value, str) or not value.startswith("http"):
                        continue
                    ext = os.path.splitext(value.split("?")[0])[1] or ".png"
                    file_path = os.path.join(skin_dir, f"{skin_name}_{key}{ext}")
                    if self.download_file(value, file_path):
                        if log_callback:
                            log_callback(f"✓ 个性主题{key}：{skin_name}")
                        downloaded_count += 1

                current_file += 1
                if progress_callback:
                    overall_percent = int((current_file / total_files) * 100)
                    progress_callback(overall_percent, f"正在处理个性主题 {skin_name}...")

        if "space_bg" in resource_types and suit_items.get("space_bg"):
            bg_dir = os.path.join(suit_dir, "空间海报")
            os.makedirs(bg_dir, exist_ok=True)

            for bg_item in suit_items["space_bg"]:
                if not self._is_running:
                    break
                if pause_check_callback:
                    pause_check_callback()
                props = bg_item.get("properties", {})
                image_pairs = {}
                for key, value in props.items():
                    if not value:
                        continue
                    match = re.match(r'image(\d+)_(landscape|portrait)', key)
                    if match:
                        num = match.group(1)
                        orientation = match.group(2)
                        if num not in image_pairs:
                            image_pairs[num] = {}
                        image_pairs[num][orientation] = value

                for num, orientations in sorted(image_pairs.items(), key=lambda x: int(x[0])):
                    if not self._is_running:
                        break
                    if pause_check_callback:
                        pause_check_callback()
                    base_name = f"{self.sanitize_filename(name)}_{num}"

                    if "landscape" in orientations:
                        img_url = orientations["landscape"]
                        img_ext = os.path.splitext(img_url.split("?")[0])[1] or ".jpg"
                        img_path = os.path.join(bg_dir, f"{base_name}_landscape{img_ext}")
                        if self.download_file(img_url, img_path):
                            if log_callback:
                                log_callback(f"✓ 空间海报横版：{base_name}")
                            downloaded_count += 1
                        current_file += 1
                        if progress_callback:
                            overall_percent = int((current_file / total_files) * 100)
                            progress_callback(overall_percent, f"正在处理空间海报 {base_name}_landscape...")

                    if "portrait" in orientations:
                        img_url = orientations["portrait"]
                        img_ext = os.path.splitext(img_url.split("?")[0])[1] or ".jpg"
                        img_path = os.path.join(bg_dir, f"{base_name}_portrait{img_ext}")
                        if self.download_file(img_url, img_path):
                            if log_callback:
                                log_callback(f"✓ 空间海报竖版：{base_name}")
                            downloaded_count += 1
                        current_file += 1
                        if progress_callback:
                            overall_percent = int((current_file / total_files) * 100)
                            progress_callback(overall_percent, f"正在处理空间海报 {base_name}_portrait...")

        if log_callback:
            log_callback(f"\n装扮下载完成，共下载 {downloaded_count} 个文件")
        return downloaded_count