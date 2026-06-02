# PubMed 文献检索桌面软件

一个面向中文用户的开源 PubMed 文献检索与导出工具。软件通过 NCBI 官方 E-utilities API 查询 PubMed，不反编译、不复制任何第三方 `.exe`，也不下载受版权保护的全文。

## 功能

- 输入关键词或 PubMed 高级检索式进行检索
- 支持最大结果数、发表年份范围、email、tool name、NCBI API key
- 批量获取题名、作者、摘要、期刊、发表年份、DOI、PMID、PubMed 链接
- 导出 CSV 或 Excel `.xlsx`
- 内置基础限速、重试和错误提示

## 安装运行

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
python -m pubmed_lit_finder
```

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e .
python -m pubmed_lit_finder
```

## 使用建议

- 建议在设置中填写 email，方便 NCBI 在异常请求时联系使用者。
- 没有 API key 时，软件默认按约 3 次/秒限速。
- 填写 NCBI API key 后，软件会按约 10 次/秒限速。
- 大批量检索请控制数量，避免给公共服务造成压力。

## 打包

可以使用 PyInstaller 打包桌面程序：

```bash
pip install pyinstaller
pyinstaller --name PubMedFinder --windowed --onefile src/pubmed_lit_finder/__main__.py
```

如需更稳定的图标、版本信息和安装包，建议后续补充 `.spec` 文件。

## 合规说明

本项目只使用 NCBI 官方 E-utilities API 获取 PubMed 元数据，不绕过权限、不抓取受限全文、不提供批量下载版权论文功能。用户应遵守 NCBI 使用政策、出版商版权政策和所在机构规范。

参考：

- [NCBI E-utilities introduction](https://www.ncbi.nlm.nih.gov/sites/books/NBK25497/)
- [NCBI API overview](https://www.ncbi.nlm.nih.gov/home/develop/api/)

## 开发测试

```bash
PYTHONPATH=src python -m unittest discover -s tests

pip install -e ".[dev]"
pytest
```

## License

MIT
