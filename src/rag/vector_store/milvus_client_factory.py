from pathlib import Path


def resolve_local_milvus_path(config) -> Path:
    """解析项目内固定的 Milvus Lite 数据文件路径。"""
    project_root = Path(__file__).resolve().parents[3]
    raw_path = config.get("vector_store.milvus.local_path", "data/milvus/milvus_demo.db")
    local_path = Path(raw_path)
    if not local_path.is_absolute():
        local_path = project_root / local_path

    local_path.parent.mkdir(parents=True, exist_ok=True)
    return local_path


def create_milvus_client(config):
    """根据配置创建 Milvus 客户端。"""
    from pymilvus import MilvusClient

    backend = config.get("vector_store.backend", "milvus")
    if backend == "zilliz_cloud":
        target = config.get("vector_store.zilliz_cloud.uri", "")
        client = MilvusClient(
            uri=target,
            token=config.get("vector_store.zilliz_cloud.api_key", ""),
        )
        return client, target

    local_path = resolve_local_milvus_path(config)
    client = MilvusClient(str(local_path))
    return client, str(local_path)