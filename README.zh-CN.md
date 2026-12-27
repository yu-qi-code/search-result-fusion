# 多路检索结果融合

[English](README.md) · 简体中文

将多个来源的排名合成一份可解释的结果列表。不同搜索引擎即使打分尺度各异，也只需提供排序后的网址和可选标题。工具完全在本地运行，无需联网、密钥或第三方依赖。

## 快速上手

在项目根目录使用 Python 3.10 或更高版本运行以下示例。

```sh
python -m rankfusion examples/rankings.json
```

```text
  1  0.032522  Harbor guide
     https://port.example/guide
     'index' #1, 'catalog' #2
  2  0.016393  Tide tables
     https://coast.example/tides
     'catalog' #1
  3  0.016129  Ferry schedule
     https://port.example/ferry?season=winter
     'index' #2
```

“港口指南”在目录中出现两次，在索引中出现一次。每个来源只计最高名次，所以总分为 1/61 + 1/62。同一来源重复列出网址不会增加得分。

试着提高目录的权重，并让靠前的名次更重要。这时“潮汐表”会以 3 分升至首位。第二条命令演示从标准输入读取并输出 JSON。

```sh
python -m rankfusion examples/rankings.json --k 0 --weight catalog 3 --limit 1
python -m rankfusion - --json < examples/rankings.json
```

## 输入和输出

输入为 UTF-8 编码的 JSON 对象。键是来源名，值是从优到次排列的数组，可以为空。每条结果需有 HTTP(S) 网址，可附带字符串标题。其他字段会被忽略。详见[输入示例](examples/rankings.json)。

```python
from rankfusion import fuse

lists = {
    "manual": [{"url": "https://docs.example/start", "title": "入门指南"}],
    "index": [{"url": "https://docs.example/start#install"}],
}
first = fuse(lists, weights={"manual": 1.5}, limit=1)[0]
assert len(first["votes"]) == 2
print(first["url"], first["score"])
```

Python 接口与 `--json` 均返回文档列表。每项包含规范化网址、标题、总分和各来源的 `votes`。每条记录保留来源、原始名次、原始网址、标题及贡献分。工具不会访问这些网址，也不会替报告脱敏。请勿公开含有私人链接的输出。

## 排名规则

- **加权倒数排名融合**。每个来源贡献 `权重 / (k + 名次)`。名次从 1 开始，重复项仍占原有位置。默认权重为 1。可多次使用 `--weight 来源名 权重` 指定不同来源，权重必须大于 0 且不超过 1e12。
- **偏移量**。默认 `k=60`，越小越看重靠前名次。允许 0 到 10 亿之间的整数。
- **并列处理**。先比较最佳原始名次，再按规范化网址的字典序排列。展示标题取自按名次和来源名排序后的第一个非空标题。排序后才应用 `--limit`。
- **网址去重**。协议和主机名转为小写，省略默认端口，空路径补斜杠。默认忽略片段和常见追踪参数（`utm_*`、`fbclid`、`gclid`）。使用哈希路由时可指定 `--keep-fragment`。不同协议、子域名、路径大小写、非空路径末尾的斜杠、查询参数顺序和重复参数仍有区别。
- **局限**。不比对页面正文、不解析跳转、不核验来源。来源之间可能互相转载，忽略片段也可能合并不同章节。重要结果需检查原始记录。

成功退出码为 0，输入或参数错误时返回 2。Python 接口遇到无效输入会抛出 `ValueError`。

## 本地测试

```sh
python -B -m unittest discover -s tests -v
python -m rankfusion --help
```

[MIT 许可证](LICENSE)
