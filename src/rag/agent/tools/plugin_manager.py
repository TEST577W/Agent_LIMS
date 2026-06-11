"""
插件管理器 - 自定义工具热加载系统

支持功能：
1. 动态发现和加载插件目录中的工具
2. 运行时热加载/卸载工具
3. 文件监控自动重载
4. 插件依赖管理

使用示例:
    # 初始化插件管理器
    plugin_manager = PluginManager()
    await plugin_manager.initialize()

    # 获取所有已加载的插件
    plugins = plugin_manager.get_all_plugins()

    # 手动触发热加载
    await plugin_manager.reload_plugin("my_tool")

    # 监听文件变化自动重载
    plugin_manager.start_watching()
"""

import asyncio
import importlib
import importlib.util
import inspect
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from enum import Enum

from loguru import logger


class PluginState(Enum):
    """插件状态"""
    UNLOADED = "unloaded"
    LOADING = "loading"
    LOADED = "loaded"
    ERROR = "error"
    DISABLED = "disabled"


@dataclass
class PluginInfo:
    """插件信息"""
    name: str
    version: str = "1.0.0"
    description: str = ""
    author: str = ""
    state: PluginState = PluginState.UNLOADED
    file_path: str = ""
    load_time: float = 0
    error_message: str = ""
    dependencies: List[str] = field(default_factory=list)


class PluginManager:
    """
    插件管理器

    负责插件的发现、加载、卸载和热加载。
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        初始化插件管理器

        Args:
            config: 插件配置
        """
        self._config = config or {}
        self._plugins: Dict[str, Any] = {}
        self._plugin_info: Dict[str, PluginInfo] = {}
        self._plugin_metadata: Dict[str, Any] = {}
        self._file_watchers: Dict[str, float] = {}
        self._watch_enabled = False
        self._watch_task: Optional[asyncio.Task] = None

        # 从配置读取
        self._plugin_dir = self._config.get("plugin_dir", "plugins")
        self._watch_interval = self._config.get("watch_interval", 2.0)
        self._auto_load = self._config.get("auto_load", True)

    @property
    def plugin_dir(self) -> Path:
        """获取插件目录路径"""
        return Path(self._plugin_dir)

    async def initialize(self) -> None:
        """初始化插件管理器，加载所有插件"""
        logger.info(f"初始化插件管理器，插件目录: {self.plugin_dir}")

        # 创建插件目录（如果不存在）
        self.plugin_dir.mkdir(parents=True, exist_ok=True)

        # 创建内置工具目录（如果不存在）
        builtin_dir = self.plugin_dir / "builtin"
        builtin_dir.mkdir(parents=True, exist_ok=True)

        if self._auto_load:
            await self.load_all_plugins()

    async def load_all_plugins(self) -> Dict[str, PluginInfo]:
        """
        加载所有插件

        Returns:
            插件信息字典
        """
        logger.info("开始加载所有插件...")

        if not self.plugin_dir.exists():
            logger.warning(f"插件目录不存在: {self.plugin_dir}")
            return {}

        # 扫描所有 .py 文件（排除 __init__.py 和以 _ 开头的文件）
        plugin_files = []
        for file_path in self.plugin_dir.rglob("*.py"):
            if file_path.name.startswith("_"):
                continue
            if file_path.name == "__init__.py":
                continue
            plugin_files.append(file_path)

        logger.info(f"发现 {len(plugin_files)} 个候选插件文件")

        load_results = {}
        for file_path in plugin_files:
            try:
                info = await self.load_plugin_from_file(file_path)
                load_results[info.name] = info
            except Exception as e:
                logger.error(f"加载插件失败 {file_path}: {e}")

        logger.info(f"插件加载完成，成功: {sum(1 for i in load_results.values() if i.state == PluginState.LOADED)}")

        return load_results

    async def load_plugin_from_file(self, file_path: Path) -> PluginInfo:
        """
        从文件加载单个插件

        Args:
            file_path: 插件文件路径

        Returns:
            插件信息
        """
        module_name = file_path.stem
        relative_path = file_path.relative_to(self.plugin_dir)
        plugin_name = str(relative_path).replace(os.sep, ".").replace(".py", "")

        # 获取文件修改时间
        mtime = file_path.stat().st_mtime
        self._file_watchers[str(file_path)] = mtime

        logger.debug(f"加载插件: {plugin_name} ({file_path})")

        # 动态导入模块
        spec = importlib.util.spec_from_file_location(module_name, file_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"无法创建模块规格: {module_name}")

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        # 查找插件类（继承自 BaseTool 或有 @tool 装饰器的函数）
        plugin_class = None
        plugin_func = None

        for name, obj in inspect.getmembers(module, inspect.isclass):
            if name.startswith("_"):
                continue
            # 检查是否是 BaseTool 的子类
            try:
                from src.rag.agent.tools.base import BaseTool
                if issubclass(obj, BaseTool) and obj is not BaseTool:
                    plugin_class = obj
                    break
            except ImportError:
                pass

        # 检查是否有 @tool 装饰的函数
        if hasattr(module, "_decorated_tools"):
            decorated_tools = getattr(module, "_decorated_tools", {})
            if decorated_tools:
                plugin_name = list(decorated_tools.keys())[0]
                plugin_func = decorated_tools[plugin_name]

        # 获取插件元数据
        plugin_info = PluginInfo(
            name=plugin_name,
            file_path=str(file_path),
            state=PluginState.LOADING,
        )

        # 从模块获取元数据
        if hasattr(module, "__plugin_meta__"):
            meta = getattr(module, "__plugin_meta__")
            plugin_info.version = meta.get("version", "1.0.0")
            plugin_info.description = meta.get("description", "")
            plugin_info.author = meta.get("author", "")
            plugin_info.dependencies = meta.get("dependencies", [])

        # 实例化并注册插件
        try:
            if plugin_class:
                plugin_instance = plugin_class()
                self._plugins[plugin_name] = plugin_instance
                plugin_info.state = PluginState.LOADED
                plugin_info.load_time = time.time()

                # 注册到工具注册表
                try:
                    from src.rag.agent.tools.base import get_tool_registry
                    registry = get_tool_registry()
                    registry.register(plugin_instance)
                    logger.info(f"插件已注册到工具注册表: {plugin_name}")
                except ImportError as e:
                    logger.warning(f"无法注册到工具注册表（Agent模块未加载）: {e}")

                logger.info(f"插件加载成功: {plugin_name}")

            elif plugin_func:
                # 装饰器函数已经被 @tool 装饰器注册过了
                plugin_info.state = PluginState.LOADED
                plugin_info.load_time = time.time()
                logger.info(f"装饰器插件已加载: {plugin_name}")

            else:
                plugin_info.state = PluginState.ERROR
                plugin_info.error_message = "未找到有效的插件类或装饰器函数"

        except Exception as e:
            plugin_info.state = PluginState.ERROR
            plugin_info.error_message = str(e)
            logger.error(f"插件实例化失败: {plugin_name}, {e}")

        self._plugin_info[plugin_name] = plugin_info
        return plugin_info

    async def reload_plugin(self, plugin_name: str) -> PluginInfo:
        """
        热重载指定插件

        Args:
            plugin_name: 插件名称

        Returns:
            插件信息
        """
        logger.info(f"热重载插件: {plugin_name}")

        # 先卸载
        await self.unload_plugin(plugin_name)

        # 查找插件文件
        plugin_file = self._find_plugin_file(plugin_name)
        if not plugin_file:
            raise FileNotFoundError(f"找不到插件文件: {plugin_name}")

        # 重新加载
        return await self.load_plugin_from_file(plugin_file)

    def _find_plugin_file(self, plugin_name: str) -> Optional[Path]:
        """查找插件文件路径"""
        # 将插件名转换为文件路径
        possible_paths = [
            self.plugin_dir / f"{plugin_name}.py",
            self.plugin_dir / plugin_name / "__init__.py",
        ]

        for path in possible_paths:
            if path.exists():
                return path

        # 递归搜索
        for file_path in self.plugin_dir.rglob("*.py"):
            if file_path.stem == plugin_name or plugin_name in str(file_path):
                return file_path

        return None

    async def unload_plugin(self, plugin_name: str) -> bool:
        """
        卸载插件

        Args:
            plugin_name: 插件名称

        Returns:
            是否成功卸载
        """
        logger.info(f"卸载插件: {plugin_name}")

        # 从工具注册表移除
        try:
            from src.rag.agent.tools.base import get_tool_registry
            registry = get_tool_registry()
            tool = registry.get_tool(plugin_name)
            if tool:
                registry._tools.pop(plugin_name, None)
                logger.debug(f"已从工具注册表移除: {plugin_name}")
        except ImportError:
            pass

        # 移除插件实例
        if plugin_name in self._plugins:
            del self._plugins[plugin_name]

        # 更新状态
        if plugin_name in self._plugin_info:
            self._plugin_info[plugin_name].state = PluginState.UNLOADED

        return True

    def get_all_plugins(self) -> Dict[str, Any]:
        """获取所有已加载的插件"""
        return self._plugins.copy()

    def get_plugin_info(self, plugin_name: str) -> Optional[PluginInfo]:
        """获取插件信息"""
        return self._plugin_info.get(plugin_name)

    def get_plugin_infos(self) -> List[PluginInfo]:
        """获取所有插件信息"""
        return list(self._plugin_info.values())

    def start_watching(self) -> None:
        """启动文件监控"""
        if self._watch_enabled:
            logger.warning("文件监控已在运行")
            return

        self._watch_enabled = True
        self._watch_task = asyncio.create_task(self._watch_files())
        logger.info("文件监控已启动")

    def stop_watching(self) -> None:
        """停止文件监控"""
        self._watch_enabled = False
        if self._watch_task:
            self._watch_task.cancel()
            self._watch_task = None
        logger.info("文件监控已停止")

    async def _watch_files(self) -> None:
        """文件监控协程"""
        while self._watch_enabled:
            try:
                await asyncio.sleep(self._watch_interval)
                await self._check_file_changes()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"文件监控出错: {e}")

    async def _check_file_changes(self) -> None:
        """检查文件变化"""
        if not self.plugin_dir.exists():
            return

        for file_path in self.plugin_dir.rglob("*.py"):
            if file_path.name.startswith("_"):
                continue
            if file_path.name == "__init__.py":
                continue

            try:
                current_mtime = file_path.stat().st_mtime
                previous_mtime = self._file_watchers.get(str(file_path))

                if previous_mtime is None:
                    # 新文件
                    self._file_watchers[str(file_path)] = current_mtime
                    relative_path = file_path.relative_to(self.plugin_dir)
                    plugin_name = str(relative_path).replace(os.sep, ".").replace(".py", "")
                    logger.info(f"发现新插件文件: {plugin_name}")
                    await self.load_plugin_from_file(file_path)

                elif current_mtime > previous_mtime:
                    # 文件已修改，触发热重载
                    self._file_watchers[str(file_path)] = current_mtime
                    relative_path = file_path.relative_to(self.plugin_dir)
                    plugin_name = str(relative_path).replace(os.sep, ".").replace(".py", "")
                    logger.info(f"检测到插件文件变化，触发热重载: {plugin_name}")
                    await self.reload_plugin(plugin_name)

            except Exception as e:
                logger.error(f"检查文件变化失败 {file_path}: {e}")

    async def close(self) -> None:
        """关闭插件管理器"""
        logger.info("关闭插件管理器...")
        self.stop_watching()

        # 卸载所有插件
        plugin_names = list(self._plugins.keys())
        for plugin_name in plugin_names:
            await self.unload_plugin(plugin_name)

        logger.info("插件管理器已关闭")


# 全局单例
_plugin_manager: Optional[PluginManager] = None


def get_plugin_manager() -> PluginManager:
    """获取全局插件管理器实例"""
    global _plugin_manager
    if _plugin_manager is None:
        from src.rag.config import get_rag_config
        config = get_rag_config()
        plugin_config = config.get("plugins", {})
        _plugin_manager = PluginManager(plugin_config)
    return _plugin_manager
