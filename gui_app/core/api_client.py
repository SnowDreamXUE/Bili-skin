from typing import Optional, List, Dict

from gui_app.config.api import (
    SEARCH_API,
    SUIT_DETAIL_API,
    DLC_DETAIL_API,
    GARB_BENEFIT_API,
    HEADERS,
)


class ApiClient:
    @staticmethod
    def search_items(keyword: str, ps: int = 20) -> List[Dict]:
        import requests  # 延迟加载：启动时不导入网络栈

        params = {"key_word": keyword, "ps": ps, "pn": 1}
        try:
            resp = requests.get(SEARCH_API, params=params, headers=HEADERS, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            if data.get("code") == 0 and data.get("data", {}).get("list"):
                return data["data"]["list"]
            return []
        except Exception as e:
            raise Exception(f"搜索失败：{str(e)}")

    @staticmethod
    def get_suit_detail(item_id: int) -> Optional[Dict]:
        import requests  # 延迟加载：启动时不导入网络栈

        params = {"item_id": item_id}
        try:
            resp = requests.get(SUIT_DETAIL_API, params=params, headers=HEADERS, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            if data.get("code") == 0:
                return data.get("data")
            return None
        except Exception as e:
            raise Exception(f"获取装扮详情失败：{str(e)}")

    @staticmethod
    def get_dlc_detail(act_id: int, lottery_id: int) -> Optional[Dict]:
        import requests  # 延迟加载：启动时不导入网络栈

        params = {"act_id": act_id, "lottery_id": lottery_id}
        try:
            resp = requests.get(DLC_DETAIL_API, params=params, headers=HEADERS, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            if data.get("code") == 0:
                return data.get("data")
            return None
        except Exception as e:
            raise Exception(f"获取收藏集详情失败：{str(e)}")

    @staticmethod
    def get_garb_benefit(item_id) -> Optional[Dict]:
        """单个装扮组件的原始权益信息；part 参数沿用接口约定。"""
        import requests  # 延迟加载：启动时不导入网络栈

        params = {"item_id": str(item_id), "part": "emoji_package"}
        try:
            resp = requests.get(GARB_BENEFIT_API, params=params, headers=HEADERS, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            if data.get("code") == 0:
                return data.get("data")
            return None
        except Exception as e:
            raise Exception(f"获取装扮权益详情失败：{str(e)}")