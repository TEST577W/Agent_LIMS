"""
示例插件 - 天气查询工具

此文件展示如何编写可热加载的自定义工具。

插件元数据
"""
__plugin_meta__ = {
    "name": "weather_tool",
    "version": "1.0.0",
    "description": "查询天气的工具插件",
    "author": "RAG Team",
    "dependencies": [],
}


import asyncio
from typing import Any

from src.rag.agent.tools.base import BaseTool


class WeatherTool(BaseTool):
    """
    天气查询工具（类方式定义）

    使用方法：
        在 plugins 目录放置此文件，启动服务后会自动加载。
        修改代码后调用 POST /agent/plugins/reload 即可热重载。

    参数：
        city: 城市名称（必填）
        days: 查询天数，1-7（可选，默认1）
    """

    name = "weather_tool"
    description = "查询指定城市的天气信息"
    category = "utility"

    async def _run(self, city: str, days: int = 1) -> Any:
        """
        查询天气

        Args:
            city: 城市名称
            days: 查询天数（1-7）

        Returns:
            天气信息字典
        """
        # 模拟天气查询
        await asyncio.sleep(0.1)

        weather_data = {
            "北京": {"temp": "25°C", "weather": "晴", "humidity": "45%"},
            "上海": {"temp": "28°C", "weather": "多云", "humidity": "60%"},
            "深圳": {"temp": "30°C", "weather": "阵雨", "humidity": "75%"},
        }

        city_weather = weather_data.get(city, {"temp": "未知", "weather": "未知", "humidity": "未知"})

        return {
            "city": city,
            "days": days,
            "weather": city_weather,
            "timestamp": asyncio.get_event_loop().time(),
        }


class TempConverterTool(BaseTool):
    """
    温度转换工具

    支持摄氏度到华氏度的转换。
    """

    name = "temp_converter"
    description = "温度单位转换工具（摄氏度↔华氏度）"
    category = "utility"

    async def _run(self, celsius: float = 0) -> str:
        """
        温度转换

        Args:
            celsius: 摄氏温度

        Returns:
            转换后的华氏温度字符串
        """
        fahrenheit = celsius * 9 / 5 + 32
        return f"{celsius}°C = {fahrenheit:.2f}°F"
