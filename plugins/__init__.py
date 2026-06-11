"""
插件目录

放置自定义工具插件文件（.py），支持热加载。

插件编写方式：
1. 继承 BaseTool 类
2. 使用 @tool 装饰器

示例：
    # 方式1：类方式
    class MyTool(BaseTool):
        name = "my_tool"
        description = "我的工具"

        async def _run(self, param1: str) -> str:
            return f"结果: {param1}"

    # 方式2：装饰器方式
    @tool(name="my_tool2", description="另一个工具")
    async def my_tool_func(param1: str) -> str:
        return f"结果: {param1}"

热加载：
    - 启动时自动加载 plugins 目录下的所有 .py 文件
    - 修改插件代码后调用 API 重载：
        POST /agent/plugins/reload
        body: {"plugin_name": "example_weather"}
    - 或启用自动监控：
        POST /agent/plugins/watch/start
"""
