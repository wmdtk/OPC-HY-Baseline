# OPC-HY Baseline

[English](README.md) · Python 3.10 及以上 · MIT 许可 · 只用标准库

把项目从 Linux 拉到 Windows，换行符可能从 LF 变成 CRLF。如何判断文件到底改了什么？这个工具会忽略文本中这类换行差异，仍能发现文字改动、末尾换行丢失和二进制文件中的单字节变化。

这是 OPC-HY 文件校验流程的独立实现。它可以脱离 Git 使用，生成的 JSON 清单只包含格式版本、相对路径、校验模式和 SHA-256 摘要。

## 试一试

```sh
git clone https://github.com/wmdtk/OPC-HY-Baseline.git
cd OPC-HY-Baseline
python opc_baseline.py create baseline.json --text README.md LICENSE --binary opc_baseline.py
python opc_baseline.py verify baseline.json
```

第一次校验会显示 `3/3 files matched`。改一下 README 中的文字，再运行最后一条命令，就能看到变动的文件名。示例特意把 Python 源码放进二进制组，让它的换行变化也能被检测出来。

可以直接运行脚本，也可以在虚拟环境中运行 `python -m pip install .`，之后用 `opc-baseline` 代替 `python opc_baseline.py`。

## 用于发布前检查

1. 在审核过的目录上创建清单，例如 `python opc_baseline.py create release.json --root dist --text notes.md --binary app.zip`。逐一列出需要检查的文件。
2. 把输出的清单 SHA-256 单独保存在可信位置。跨平台复制时保留清单的原始字节。如果用 Git 管理，可在 `.gitattributes` 中加入 `release.json -text`。
3. 运行 `python opc_baseline.py verify release.json --root dist --pin EXPECTED_SHA256`，将最后的占位符替换为之前保存的小写摘要。即使有人从清单中删掉一项，这一步也能发现变化。

| 参数 | 校验规则 |
| --- | --- |
| `--text` | 严格按 UTF-8 解码，CRLF 统一为 LF，遇到单独的 CR 会报错。保留 BOM 和其他字符。 |
| `--binary` | 逐字节校验，适用于压缩包、图片、非 UTF-8 文件和要求字节完全相同的内容。 |
| `--root` | 指定被校验文件的根目录。清单本身的相对路径仍以当前工作目录为准。 |

文件名使用正斜杠分隔的相对路径。工具会拒绝路径越界、根目录内的链接、重复路径和常见的 Windows 文件名冲突。创建清单时不会覆盖同名文件。更新基线时可另存一份，审查差异后再替换。

**适用范围**　只检查列出的文件。没有单独保存的可信摘要时，文件和清单一起变化可能仍通过校验。请在可信且校验期间保持稳定的目录中运行。文件名也可能涉及隐私，共享清单前请先检查。

**退出码**　0 表示成功，1 表示存在未通过校验的文件，2 表示命令、创建清单、读取清单或固定摘要校验出错。

## 参与开发

运行 `python -m unittest -v` 执行测试。反馈问题时，请附操作系统、Python 版本、运行命令和能复现问题的最小模拟样例，避免上传真实业务文件和清单。

[MIT 许可证](LICENSE)
