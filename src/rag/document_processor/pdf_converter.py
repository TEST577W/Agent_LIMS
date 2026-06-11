"""
PDF 转 Markdown 转换器

支持多种转换引擎：
- marker: 高质量转换，保留表格/标题结构
- pymupdf: 轻量级快速转换
- docling: IBM 开源引擎
"""

import asyncio
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field

from loguru import logger

from src.rag.config import get_rag_config


@dataclass
class ConversionResult:
    """PDF 转换结果"""
    source_path: str
    markdown_text: str
    page_count: int
    metadata: dict = field(default_factory=dict)
    success: bool = True
    error_message: str = ""


class PDFConverter:
    """PDF 转 Markdown 转换器"""

    def __init__(self, config=None):
        self.config = config or get_rag_config()
        self.engine = self.config.get("document_processor.pdf_converter.engine", "marker")
        self.preserve_tables = self.config.get("document_processor.pdf_converter.preserve_tables", True)
        self.preserve_images = self.config.get("document_processor.pdf_converter.preserve_images", False)
        self.ocr_lang = self.config.get("document_processor.pdf_converter.ocr_lang", "chi_sim+eng")
        self._output_dir = self.config.get("document_processor.pdf_converter.output_dir", "files/markdown")

    @property
    def output_dir(self) -> Path:
        """获取输出目录（绝对路径）"""
        base = Path(__file__).resolve().parent.parent.parent.parent
        out = base / self._output_dir
        out.mkdir(parents=True, exist_ok=True)
        return out

    async def convert(
        self,
        pdf_path: str,
        output_path: Optional[str] = None,
    ) -> ConversionResult:
        """
        将 PDF 转换为 Markdown

        Args:
            pdf_path: PDF 文件路径
            output_path: 输出 Markdown 文件路径（可选，不指定则自动生成）

        Returns:
            ConversionResult: 转换结果
        """
        pdf = Path(pdf_path)
        if not pdf.exists():
            return ConversionResult(
                source_path=pdf_path,
                markdown_text="",
                page_count=0,
                success=False,
                error_message=f"文件不存在: {pdf_path}",
            )

        if not pdf.suffix.lower() == ".pdf":
            return ConversionResult(
                source_path=pdf_path,
                markdown_text="",
                page_count=0,
                success=False,
                error_message=f"非 PDF 文件: {pdf_path}",
            )

        try:
            if self.engine == "marker":
                result = await self._convert_marker(pdf, output_path)
            elif self.engine == "pymupdf":
                result = await self._convert_pymupdf(pdf, output_path)
            elif self.engine == "docling":
                result = await self._convert_docling(pdf, output_path)
            else:
                return ConversionResult(
                    source_path=pdf_path,
                    markdown_text="",
                    page_count=0,
                    success=False,
                    error_message=f"不支持的转换引擎: {self.engine}",
                )

            # 保存到文件
            if output_path:
                out = Path(output_path)
            else:
                out = self.output_dir / f"{pdf.stem}.md"

            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(result.markdown_text, encoding="utf-8")
            result.metadata["output_path"] = str(out)
            logger.info(f"PDF 转换完成: {pdf_path} → {out} ({result.page_count} 页)")
            return result

        except Exception as e:
            logger.error(f"PDF 转换失败: {pdf_path}, 错误: {e}")
            return ConversionResult(
                source_path=pdf_path,
                markdown_text="",
                page_count=0,
                success=False,
                error_message=str(e),
            )

    async def _convert_marker(self, pdf_path: Path, output_path: Optional[str] = None) -> ConversionResult:
        """使用 marker 引擎转换"""
        from marker.convert import convert_single_pdf
        from marker.models import load_all_models

        model_lst = load_all_models()
        full_text, _, _ = convert_single_pdf(
            str(pdf_path),
            model_lst,
            batch_size=1,
            ocr_all_pages=False,
        )

        page_count = self._count_pages(pdf_path)
        return ConversionResult(
            source_path=str(pdf_path),
            markdown_text=full_text,
            page_count=page_count,
            metadata={"engine": "marker"},
        )

    async def _convert_pymupdf(self, pdf_path: Path, output_path: Optional[str] = None) -> ConversionResult:
        """使用 PyMuPDF 引擎转换"""
        import fitz  # pymupdf

        doc = fitz.open(str(pdf_path))
        pages_md = []

        for page_num, page in enumerate(doc, 1):
            # 提取文本
            text = page.get_text("text")
            if not text.strip():
                continue

            # 简单的 Markdown 格式化
            lines = text.split("\n")
            formatted_lines = []
            for line in lines:
                stripped = line.strip()
                if not stripped:
                    formatted_lines.append("")
                    continue
                # 检测标题（字号较大的文本视为标题）
                formatted_lines.append(stripped)

            pages_md.append(f"## 第 {page_num} 页\n\n" + "\n".join(formatted_lines))

        # 提取表格
        if self.preserve_tables:
            for page_num, page in enumerate(doc, 1):
                tables = page.find_tables()
                if tables and tables.tables:
                    for i, table in enumerate(tables.tables, 1):
                        table_md = self._table_to_markdown(table.extract())
                        pages_md.append(f"\n### 表格 {i} (第 {page_num} 页)\n\n{table_md}\n")

        markdown_text = "\n\n---\n\n".join(pages_md)
        page_count = len(doc)
        doc.close()

        return ConversionResult(
            source_path=str(pdf_path),
            markdown_text=markdown_text,
            page_count=page_count,
            metadata={"engine": "pymupdf"},
        )

    async def _convert_docling(self, pdf_path: Path, output_path: Optional[str] = None) -> ConversionResult:
        """使用 docling 引擎转换"""
        from docling.document_converter import DocumentConverter

        converter = DocumentConverter()
        result = converter.convert(str(pdf_path))
        markdown_text = result.document.export_to_markdown()
        page_count = len(result.pages) if hasattr(result, "pages") else 0

        return ConversionResult(
            source_path=str(pdf_path),
            markdown_text=markdown_text,
            page_count=page_count,
            metadata={"engine": "docling"},
        )

    # -------------------- 辅助方法 --------------------
    @staticmethod
    def _count_pages(pdf_path: Path) -> int:
        """获取 PDF 页数"""
        import fitz
        doc = fitz.open(str(pdf_path))
        count = len(doc)
        doc.close()
        return count

    @staticmethod
    def _table_to_markdown(table_data) -> str:
        """将表格数据转为 Markdown 表格"""
        if not table_data:
            return ""
        lines = []
        for i, row in enumerate(table_data):
            cells = [str(cell).replace("|", "\\|").replace("\n", " ") if cell else "" for cell in row]
            lines.append("| " + " | ".join(cells) + " |")
            if i == 0:
                lines.append("| " + " | ".join(["---"] * len(cells)) + " |")
        return "\n".join(lines)

    async def batch_convert(self, pdf_paths: list[str]) -> list[ConversionResult]:
        """批量转换 PDF 文件"""
        tasks = [self.convert(p) for p in pdf_paths]
        return await asyncio.gather(*tasks)
